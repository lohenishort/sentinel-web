"""Async PostgreSQL repositories with tenant-scoped transactions."""

from __future__ import annotations

import json
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from datetime import datetime
from typing import Any
from uuid import NAMESPACE_URL, UUID, uuid5

from sentinel_web_config import DatabaseSettings
from sentinel_web_models import (
    ApiKeyRecord,
    Artifact,
    AuditEvent,
    CrawlJob,
    CrawlJobStatus,
    Finding,
    Membership,
    Organization,
    Page,
    Role,
    Site,
    User,
    utc_now,
)
from sentinel_web_storage import StorageError, StorageTransaction
from sqlalchemy import and_, select, update
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from .content_tables import findings, links, pages, resources
from .tables import (
    api_keys,
    artifacts,
    audit_events,
    crawl_jobs,
    memberships,
    organizations,
    sites,
    users,
)


class PostgresRepository:
    """Production async storage implementation for tenant-scoped control-plane state."""

    def __init__(self, settings: DatabaseSettings, engine: AsyncEngine | None = None) -> None:
        """Initialize an async PostgreSQL repository and connection pool."""
        if not settings.is_postgres:
            raise ValueError("PostgresRepository requires a PostgreSQL URL")
        self.engine = engine or create_async_engine(
            settings.url,
            pool_size=settings.pool_size,
            max_overflow=settings.max_overflow,
            pool_timeout=settings.pool_timeout,
            pool_pre_ping=True,
        )
        self.sessions = async_sessionmaker(self.engine, expire_on_commit=False)

    async def healthcheck(self) -> None:
        """Verify PostgreSQL connectivity."""
        from sqlalchemy import text

        async with self.sessions() as session:
            await session.execute(text("SELECT 1"))

    async def get_organization(self, tenant_id: UUID) -> Organization | None:
        """Return an organization by tenant identifier."""
        async with self.sessions() as session:
            row = (
                (
                    await session.execute(
                        select(organizations).where(organizations.c.id == tenant_id)
                    )
                )
                .mappings()
                .one_or_none()
            )
        return _organization(row) if row else None

    async def get_user(self, user_id: UUID) -> User | None:
        """Return an authenticated principal by identifier."""
        async with self.sessions() as session:
            row = (
                (await session.execute(select(users).where(users.c.id == user_id)))
                .mappings()
                .one_or_none()
            )
        return _user(row) if row else None

    async def get_membership(self, tenant_id: UUID, user_id: UUID) -> Membership | None:
        """Return a user's authoritative role within one tenant."""
        async with self.sessions() as session:
            row = (
                (
                    await session.execute(
                        select(memberships).where(
                            and_(
                                memberships.c.tenant_id == tenant_id,
                                memberships.c.user_id == user_id,
                            )
                        )
                    )
                )
                .mappings()
                .one_or_none()
            )
        return _membership(row) if row else None

    async def get_api_key_by_prefix(
        self, tenant_id: UUID, prefix: str
    ) -> ApiKeyRecord | None:
        """Return an API key by its tenant-scoped public prefix."""
        async with self.sessions() as session:
            row = (
                (
                    await session.execute(
                        select(api_keys).where(
                            and_(
                                api_keys.c.tenant_id == tenant_id,
                                api_keys.c.prefix == prefix,
                            )
                        )
                    )
                )
                .mappings()
                .one_or_none()
            )
        return _api_key(row) if row else None

    async def get_latest_audit_event(self, tenant_id: UUID) -> AuditEvent | None:
        """Return the tail of one tenant's audit chain."""
        async with self.sessions() as session:
            row = (
                (
                    await session.execute(
                        select(audit_events)
                        .where(audit_events.c.tenant_id == tenant_id)
                        .order_by(audit_events.c.occurred_at.desc(), audit_events.c.id.desc())
                        .limit(1)
                    )
                )
                .mappings()
                .one_or_none()
            )
        return _audit_event(row) if row else None

    async def get_site(self, tenant_id: UUID, site_id: UUID) -> Site | None:
        """Return a site only within its tenant namespace."""
        async with self.sessions() as session:
            row = (
                (
                    await session.execute(
                        select(sites).where(
                            and_(sites.c.tenant_id == tenant_id, sites.c.id == site_id)
                        )
                    )
                )
                .mappings()
                .one_or_none()
            )
        return _site(row) if row else None

    async def get_job(self, tenant_id: UUID, job_id: UUID) -> CrawlJob | None:
        """Return a crawl job only within its tenant namespace."""
        async with self.sessions() as session:
            row = (
                (
                    await session.execute(
                        select(crawl_jobs).where(
                            and_(crawl_jobs.c.tenant_id == tenant_id, crawl_jobs.c.id == job_id)
                        )
                    )
                )
                .mappings()
                .one_or_none()
            )
        return _job(row) if row else None

    async def get_job_by_idempotency(
        self, tenant_id: UUID, idempotency_key: str
    ) -> CrawlJob | None:
        """Return an existing tenant job for an idempotency key."""
        async with self.sessions() as session:
            row = (
                (
                    await session.execute(
                        select(crawl_jobs).where(
                            and_(
                                crawl_jobs.c.tenant_id == tenant_id,
                                crawl_jobs.c.idempotency_key == idempotency_key,
                            )
                        )
                    )
                )
                .mappings()
                .one_or_none()
            )
        return _job(row) if row else None

    async def list_jobs(
        self, tenant_id: UUID, *, cursor: str | None = None, limit: int = 50
    ) -> list[CrawlJob]:
        """List tenant jobs with bounded cursor pagination."""
        if not 1 <= limit <= 100:
            raise ValueError("limit must be between 1 and 100")
        statement = (
            select(crawl_jobs)
            .where(crawl_jobs.c.tenant_id == tenant_id)
            .order_by(crawl_jobs.c.created_at.desc())
            .limit(limit)
        )
        if cursor:
            statement = statement.where(crawl_jobs.c.id < UUID(cursor))
        async with self.sessions() as session:
            rows = (await session.execute(statement)).mappings().all()
        return [_job(row) for row in rows]

    @asynccontextmanager
    async def transaction(self) -> AsyncIterator["PostgresTransaction"]:
        """Yield an atomic transaction and rollback on every exception."""
        async with self.sessions() as session:
            transaction = PostgresTransaction(session)
            try:
                yield transaction
                await session.commit()
            except BaseException:
                await session.rollback()
                raise

    async def close(self) -> None:
        """Dispose the engine connection pool."""
        await self.engine.dispose()


class PostgresTransaction(StorageTransaction):
    """Unit of work using one SQLAlchemy async session."""

    def __init__(self, session: AsyncSession) -> None:
        """Initialize the unit of work with one async session."""
        self.session = session

    async def create_organization(self, organization: Organization) -> Organization:
        """Insert a top-level tenant organization."""
        await self.session.execute(
            organizations.insert().values(
                id=organization.id,
                name=organization.name,
                slug=organization.slug,
                created_at=organization.created_at,
                active=organization.active,
            )
        )
        return organization

    async def create_user(self, user: User) -> User:
        """Insert an authenticated principal."""
        await self.session.execute(
            users.insert().values(
                id=user.id,
                subject=user.subject,
                email=user.email,
                display_name=user.display_name,
                created_at=user.created_at,
                active=user.active,
            )
        )
        return user

    async def create_membership(self, membership: Membership) -> Membership:
        """Insert or update a user's tenant role."""
        statement = insert(memberships).values(
            id=membership.id,
            tenant_id=membership.tenant_id,
            user_id=membership.user_id,
            role=membership.role.value,
            created_at=membership.created_at,
        )
        await self.session.execute(
            statement.on_conflict_do_update(
                constraint="uq_memberships_tenant_user",
                set_={"role": statement.excluded.role},
            )
        )
        return membership

    async def create_api_key(self, record: ApiKeyRecord) -> ApiKeyRecord:
        """Insert a non-recoverable tenant API-key record."""
        await self.session.execute(
            api_keys.insert().values(
                id=record.id,
                tenant_id=record.tenant_id,
                name=record.name,
                key_hash=record.key_hash,
                prefix=record.prefix,
                role=record.role.value,
                created_at=record.created_at,
                expires_at=record.expires_at,
                revoked_at=record.revoked_at,
            )
        )
        return record

    async def create_site(self, site: Site) -> Site:
        """Insert a tenant-owned site."""
        await self.session.execute(
            sites.insert().values(
                id=site.id,
                tenant_id=site.tenant_id,
                name=site.name,
                seed_url=site.seed_url,
                normalized_url=site.normalized_url,
                created_at=site.created_at,
                active=site.active,
            )
        )
        return site

    async def create_job(self, job: CrawlJob) -> CrawlJob:
        """Insert a durable idempotent crawl job."""
        await self.session.execute(
            crawl_jobs.insert().values(
                id=job.id,
                tenant_id=job.tenant_id,
                site_id=job.site_id,
                idempotency_key=job.idempotency_key,
                status=job.status.value,
                version=job.version,
                requested_by=job.requested_by,
                config=job.config,
                created_at=job.created_at,
                started_at=job.started_at,
                finished_at=job.finished_at,
                pages_crawled=job.pages_crawled,
                findings_count=job.findings_count,
                error_summary=job.error_summary,
            )
        )
        return job

    async def update_job(self, job: CrawlJob, expected_version: int) -> CrawlJob:
        """Persist a job transition using optimistic concurrency."""
        result = await self.session.execute(
            update(crawl_jobs)
            .where(
                and_(
                    crawl_jobs.c.id == job.id,
                    crawl_jobs.c.tenant_id == job.tenant_id,
                    crawl_jobs.c.version == expected_version,
                )
            )
            .values(
                status=job.status.value,
                version=job.version,
                started_at=job.started_at,
                finished_at=job.finished_at,
                pages_crawled=job.pages_crawled,
                findings_count=job.findings_count,
                error_summary=job.error_summary,
            )
        )
        if result.rowcount != 1:
            raise StorageError("Crawl job update lost an optimistic-concurrency race")
        return job

    async def persist_page(
        self,
        tenant_id: UUID,
        job_id: UUID,
        page: Page,
        *,
        raw_artifact_key: str | None,
        document_artifact_key: str,
    ) -> UUID:
        """Upsert a parsed page and replace its deterministic child rows."""
        page_id = _stable_uuid(tenant_id, job_id, page.normalized_url)
        crawled_at = _datetime_or_now(page.crawled_at)
        headers = json.loads(page.headers) if page.headers else {}
        statement = insert(pages).values(
            id=page_id,
            tenant_id=tenant_id,
            job_id=job_id,
            url=page.url,
            normalized_url=page.normalized_url,
            title=page.title,
            description=page.description,
            headers=headers,
            visible_text=page.visible_text,
            dom_hash=page.dom_hash,
            page_hash=page.page_hash,
            http_status=page.http_status,
            content_type=page.content_type,
            depth=page.depth,
            raw_artifact_key=raw_artifact_key,
            document_artifact_key=document_artifact_key,
            crawled_at=crawled_at,
            error=page.error,
        )
        await self.session.execute(
            statement.on_conflict_do_update(
                constraint="uq_pages_tenant_job_url",
                set_={
                    "url": statement.excluded.url,
                    "title": statement.excluded.title,
                    "description": statement.excluded.description,
                    "headers": statement.excluded.headers,
                    "visible_text": statement.excluded.visible_text,
                    "dom_hash": statement.excluded.dom_hash,
                    "page_hash": statement.excluded.page_hash,
                    "http_status": statement.excluded.http_status,
                    "content_type": statement.excluded.content_type,
                    "depth": statement.excluded.depth,
                    "raw_artifact_key": statement.excluded.raw_artifact_key,
                    "document_artifact_key": statement.excluded.document_artifact_key,
                    "crawled_at": statement.excluded.crawled_at,
                    "error": statement.excluded.error,
                },
            )
        )
        return page_id

    async def replace_page_children(
        self,
        tenant_id: UUID,
        page_id: UUID,
        page_links: list[Any],
        page_resources: list[Any],
    ) -> None:
        """Replace link and resource projections for an idempotent page parse."""
        await self.session.execute(
            links.delete().where(
                and_(links.c.tenant_id == tenant_id, links.c.page_id == page_id)
            )
        )
        await self.session.execute(
            resources.delete().where(
                and_(resources.c.tenant_id == tenant_id, resources.c.page_id == page_id)
            )
        )
        if page_links:
            await self.session.execute(
                links.insert(),
                [
                    {
                        "id": _stable_uuid(tenant_id, page_id, "link", position),
                        "tenant_id": tenant_id,
                        "page_id": page_id,
                        "position": position,
                        "target_url": link.target_url,
                        "link_type": link.link_type,
                        "anchor_text": link.anchor_text,
                        "rel_attributes": link.rel_attributes,
                        "is_broken": link.is_broken,
                    }
                    for position, link in enumerate(page_links)
                ],
            )
        if page_resources:
            await self.session.execute(
                resources.insert(),
                [
                    {
                        "id": _stable_uuid(tenant_id, page_id, "resource", position),
                        "tenant_id": tenant_id,
                        "page_id": page_id,
                        "position": position,
                        "url": resource.url,
                        "resource_type": resource.resource_type,
                        "content": resource.content,
                        "size_bytes": resource.size_bytes,
                    }
                    for position, resource in enumerate(page_resources)
                ],
            )

    async def record_findings(
        self,
        tenant_id: UUID,
        job_id: UUID,
        page_id: UUID,
        page_findings: list[Finding],
    ) -> None:
        """Replace one page's deterministic finding projection."""
        await self.session.execute(
            findings.delete().where(
                and_(
                    findings.c.tenant_id == tenant_id,
                    findings.c.job_id == job_id,
                    findings.c.page_id == page_id,
                )
            )
        )
        if page_findings:
            created_at = utc_now()
            await self.session.execute(
                findings.insert(),
                [
                    {
                        "id": _stable_uuid(
                            tenant_id,
                            job_id,
                            page_id,
                            finding.analyzer,
                            finding.finding_type,
                            position,
                        ),
                        "tenant_id": tenant_id,
                        "job_id": job_id,
                        "page_id": page_id,
                        "position": position,
                        "analyzer": finding.analyzer,
                        "finding_type": finding.finding_type,
                        "severity": finding.severity,
                        "title": finding.title,
                        "description": finding.description,
                        "evidence": finding.evidence,
                        "recommendation": finding.recommendation,
                        "location": finding.location,
                        "created_at": created_at,
                    }
                    for position, finding in enumerate(page_findings)
                ],
            )

    async def record_artifact(self, artifact: Artifact) -> Artifact:
        """Insert immutable artifact metadata."""
        await self.session.execute(
            artifacts.insert().values(
                id=artifact.id,
                tenant_id=artifact.tenant_id,
                job_id=artifact.job_id,
                kind=artifact.kind.value,
                object_key=artifact.object_key,
                sha256=artifact.sha256,
                size_bytes=artifact.size_bytes,
                content_type=artifact.content_type,
                created_at=artifact.created_at,
                encryption=artifact.encryption,
                retention_until=artifact.retention_until,
            )
        )
        return artifact

    async def acquire_audit_lock(self, tenant_id: UUID) -> None:
        """Serialize one tenant's audit-chain append with an advisory lock."""
        from sqlalchemy import text

        await self.session.execute(
            text("SELECT pg_advisory_xact_lock(hashtextextended(:tenant_id, 0))"),
            {"tenant_id": str(tenant_id)},
        )

    async def get_latest_audit_event(self, tenant_id: UUID) -> AuditEvent | None:
        """Return the tenant audit tail within this transaction."""
        row = (
            (
                await self.session.execute(
                    select(audit_events)
                    .where(audit_events.c.tenant_id == tenant_id)
                    .order_by(audit_events.c.occurred_at.desc(), audit_events.c.id.desc())
                    .limit(1)
                )
            )
            .mappings()
            .one_or_none()
        )
        return _audit_event(row) if row else None

    async def append_audit(self, event: AuditEvent) -> AuditEvent:
        """Append one immutable hash-chained audit event."""
        await self.session.execute(
            audit_events.insert().values(
                id=event.id,
                tenant_id=event.tenant_id,
                action=event.action,
                resource_type=event.resource_type,
                resource_id=event.resource_id,
                actor_id=event.actor_id,
                payload=event.payload,
                previous_hash=event.previous_hash,
                event_hash=event.event_hash,
                occurred_at=event.occurred_at,
                request_id=event.request_id,
            )
        )
        return event


def _stable_uuid(*parts: object) -> UUID:
    """Generate a stable UUID for an idempotent content projection."""
    return uuid5(NAMESPACE_URL, ":".join(str(part) for part in parts))


def _datetime_or_now(value: str | None) -> datetime:
    """Parse a serialized crawl timestamp, defaulting to current UTC."""
    if value is None:
        return utc_now()
    return datetime.fromisoformat(value)


def _organization(row: Any) -> Organization:
    return Organization(
        id=row["id"],
        name=row["name"],
        slug=row["slug"],
        created_at=row["created_at"],
        active=row["active"],
    )


def _user(row: Any) -> User:
    return User(
        id=row["id"],
        subject=row["subject"],
        email=row["email"],
        display_name=row["display_name"],
        created_at=row["created_at"],
        active=row["active"],
    )


def _membership(row: Any) -> Membership:
    return Membership(
        id=row["id"],
        tenant_id=row["tenant_id"],
        user_id=row["user_id"],
        role=Role(row["role"]),
        created_at=row["created_at"],
    )


def _api_key(row: Any) -> ApiKeyRecord:
    return ApiKeyRecord(
        id=row["id"],
        tenant_id=row["tenant_id"],
        name=row["name"],
        key_hash=bytes(row["key_hash"]),
        prefix=row["prefix"],
        role=Role(row["role"]),
        created_at=row["created_at"],
        expires_at=row["expires_at"],
        revoked_at=row["revoked_at"],
    )


def _audit_event(row: Any) -> AuditEvent:
    return AuditEvent(
        id=row["id"],
        tenant_id=row["tenant_id"],
        action=row["action"],
        resource_type=row["resource_type"],
        resource_id=row["resource_id"],
        actor_id=row["actor_id"],
        payload=row["payload"],
        previous_hash=row["previous_hash"],
        event_hash=row["event_hash"],
        occurred_at=row["occurred_at"],
        request_id=row["request_id"],
    )


def _site(row: Any) -> Site:
    return Site(
        id=row["id"],
        tenant_id=row["tenant_id"],
        name=row["name"],
        seed_url=row["seed_url"],
        normalized_url=row["normalized_url"],
        created_at=row["created_at"],
        active=row["active"],
    )


def _job(row: Any) -> CrawlJob:
    return CrawlJob(
        id=row["id"],
        tenant_id=row["tenant_id"],
        site_id=row["site_id"],
        idempotency_key=row["idempotency_key"],
        status=CrawlJobStatus(row["status"]),
        version=row["version"],
        requested_by=row["requested_by"],
        config=row["config"],
        created_at=row["created_at"],
        started_at=row["started_at"],
        finished_at=row["finished_at"],
        pages_crawled=row["pages_crawled"],
        findings_count=row["findings_count"],
        error_summary=row["error_summary"],
    )
