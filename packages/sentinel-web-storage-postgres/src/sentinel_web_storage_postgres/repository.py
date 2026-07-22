"""Async PostgreSQL repositories with tenant-scoped transactions."""

from __future__ import annotations

from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Any
from uuid import UUID

from sentinel_web_config import DatabaseSettings
from sentinel_web_models import (
    Artifact,
    AuditEvent,
    CrawlJob,
    CrawlJobStatus,
    Organization,
    Site,
    User,
)
from sentinel_web_storage import StorageError, StorageTransaction
from sqlalchemy import and_, select, update
from sqlalchemy.ext.asyncio import (
    AsyncEngine,
    AsyncSession,
    async_sessionmaker,
    create_async_engine,
)

from .tables import artifacts, audit_events, crawl_jobs, organizations, sites, users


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
