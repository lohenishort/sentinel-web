"""Async tenant-scoped storage, queue, lease, and blob contracts."""

from __future__ import annotations

from contextlib import AbstractAsyncContextManager
from datetime import datetime
from typing import Protocol, runtime_checkable
from uuid import UUID

from sentinel_web_models import (
    ApiKeyRecord,
    Artifact,
    AuditEvent,
    CrawlJob,
    Finding,
    FrontierEntry,
    Membership,
    Organization,
    Page,
    QueueMessage,
    Site,
    StoredBlob,
    TaskEnvelope,
    User,
)


@runtime_checkable
class StorageTransaction(Protocol):
    """Unit-of-work operations that commit atomically."""

    async def create_organization(self, organization: Organization) -> Organization:
        """Create a top-level tenant organization."""
        ...

    async def create_user(self, user: User) -> User:
        """Create an authenticated principal."""
        ...

    async def create_membership(self, membership: Membership) -> Membership:
        """Create or update a user's tenant role."""
        ...

    async def create_api_key(self, record: ApiKeyRecord) -> ApiKeyRecord:
        """Create a hashed tenant API-key record."""
        ...

    async def create_site(self, site: Site) -> Site:
        """Create a tenant-owned site."""
        ...

    async def create_job(self, job: CrawlJob) -> CrawlJob:
        """Create a durable crawl job."""
        ...

    async def update_job(self, job: CrawlJob, expected_version: int) -> CrawlJob:
        """Update a job only when its optimistic version matches."""
        ...

    async def persist_page(
        self,
        tenant_id: UUID,
        job_id: UUID,
        page: Page,
        *,
        raw_artifact_key: str | None,
        document_artifact_key: str,
    ) -> UUID:
        """Persist a parsed page idempotently and return its stable identifier."""
        ...

    async def replace_page_children(
        self,
        tenant_id: UUID,
        page_id: UUID,
        page_links: list[object],
        page_resources: list[object],
    ) -> None:
        """Replace link and resource projections for one parsed page."""
        ...

    async def record_findings(
        self,
        tenant_id: UUID,
        job_id: UUID,
        page_id: UUID,
        findings: list[Finding],
    ) -> None:
        """Persist deterministic findings idempotently for one page."""
        ...

    async def record_artifact(self, artifact: Artifact) -> Artifact:
        """Record metadata for an immutable external artifact."""
        ...

    async def acquire_audit_lock(self, tenant_id: UUID) -> None:
        """Serialize audit-chain appends for one tenant within the transaction."""
        ...

    async def get_latest_audit_event(self, tenant_id: UUID) -> AuditEvent | None:
        """Get the tenant audit-chain tail inside the transaction."""
        ...

    async def append_audit(self, event: AuditEvent) -> AuditEvent:
        """Append an immutable audit event."""
        ...

    async def enqueue_frontier(
        self,
        tenant_id: UUID,
        job_id: UUID,
        url: str,
        *,
        depth: int,
        max_depth: int,
        max_pages: int,
        discovered_from: str | None = None,
    ) -> FrontierEntry | None:
        """Add a URL to the crawl frontier if within bounds and not already present."""
        ...

    async def claim_frontier(
        self,
        tenant_id: UUID,
        job_id: UUID,
        *,
        worker_id: str,
        lease_seconds: int,
        url: str | None = None,
        now: datetime | None = None,
    ) -> FrontierEntry | None:
        """Claim the shallowest pending or expired frontier entry."""
        ...

    async def complete_frontier(
        self,
        entry: FrontierEntry,
        *,
        etag: str | None = None,
        last_modified: str | None = None,
    ) -> FrontierEntry:
        """Mark a claimed frontier entry as complete."""
        ...

    async def fail_frontier(self, entry: FrontierEntry, error: str) -> FrontierEntry:
        """Mark a claimed frontier entry as failed."""
        ...

    async def get_frontier(self, tenant_id: UUID, job_id: UUID, url: str) -> FrontierEntry | None:
        """Look up one frontier entry."""
        ...

    async def get_job_frontier_pending_count(self, tenant_id: UUID, job_id: UUID) -> int:
        """Get the count of pending or claimed frontier entries for a job."""
        ...


@runtime_checkable
class StorageBackend(Protocol):
    """Tenant-aware async repository boundary for all pipeline services."""

    async def healthcheck(self) -> None:
        """Verify the durable backend is reachable."""
        ...

    async def get_organization(self, tenant_id: UUID) -> Organization | None:
        """Get an organization by its tenant identifier."""
        ...

    async def get_user(self, user_id: UUID) -> User | None:
        """Get a user by identifier."""
        ...

    async def get_membership(self, tenant_id: UUID, user_id: UUID) -> Membership | None:
        """Get a user's authoritative tenant role."""
        ...

    async def get_api_key_by_prefix(self, tenant_id: UUID, prefix: str) -> ApiKeyRecord | None:
        """Get a tenant API-key record by its non-secret prefix."""
        ...

    async def get_latest_audit_event(self, tenant_id: UUID) -> AuditEvent | None:
        """Get the latest event in a tenant's audit chain."""
        ...

    async def get_site(self, tenant_id: UUID, site_id: UUID) -> Site | None:
        """Get a site inside a tenant namespace."""
        ...

    async def get_job(self, tenant_id: UUID, job_id: UUID) -> CrawlJob | None:
        """Get a job inside a tenant namespace."""
        ...

    async def get_job_by_idempotency(
        self, tenant_id: UUID, idempotency_key: str
    ) -> CrawlJob | None:
        """Find an existing job for a tenant-scoped idempotency key."""
        ...

    async def list_jobs(
        self,
        tenant_id: UUID,
        *,
        cursor: str | None = None,
        limit: int = 50,
    ) -> list[CrawlJob]:
        """List jobs with tenant-scoped cursor pagination."""
        ...

    async def list_pages(self, tenant_id: UUID, job_id: UUID) -> list[Page]:
        """List all pages crawled for a job."""
        ...

    async def list_findings(self, tenant_id: UUID, job_id: UUID) -> list[Finding]:
        """List all findings recorded for a job."""
        ...

    def transaction(self) -> AbstractAsyncContextManager[StorageTransaction]:
        """Open an atomic storage unit of work."""
        ...

    async def close(self) -> None:
        """Release backend resources."""
        ...


@runtime_checkable
class TaskQueue(Protocol):
    """Durable-delivery queue abstraction used by workers."""

    async def publish(self, envelope: TaskEnvelope) -> str:
        """Publish a versioned task and return its receipt ID."""
        ...

    async def receive(self, stage: str, timeout: float = 1.0) -> QueueMessage | None:
        """Receive one task from a stage queue."""
        ...

    async def acknowledge(self, stage: str, message_id: str) -> None:
        """Acknowledge a completed task receipt."""
        ...

    async def reject(self, stage: str, message_id: str, *, requeue: bool) -> None:
        """Reject a task, optionally leaving it available for retry."""
        ...

    async def close(self) -> None:
        """Release queue resources."""
        ...


@runtime_checkable
class LeaseStore(Protocol):
    """Distributed lease and cancellation contract."""

    async def acquire(self, key: str, owner: str, ttl_seconds: int) -> bool:
        """Acquire a lease when it has no current owner."""
        ...

    async def renew(self, key: str, owner: str, ttl_seconds: int) -> bool:
        """Renew a lease only when the caller still owns it."""
        ...

    async def release(self, key: str, owner: str) -> None:
        """Release an owner-matching lease."""
        ...

    async def is_cancelled(self, job_id: UUID) -> bool:
        """Check whether a job cancellation was requested."""
        ...

    async def request_cancellation(self, job_id: UUID) -> None:
        """Request cancellation for a job."""
        ...


@runtime_checkable
class BlobStore(Protocol):
    """Immutable artifact store shared by S3 and filesystem adapters."""

    async def put(
        self,
        tenant_id: UUID,
        key: str,
        content: bytes,
        *,
        content_type: str,
    ) -> StoredBlob:
        """Write immutable bytes and return checksum metadata."""
        ...

    async def get(self, tenant_id: UUID, key: str) -> bytes:
        """Read tenant-scoped bytes."""
        ...

    async def delete(self, tenant_id: UUID, key: str) -> None:
        """Delete tenant-scoped bytes."""
        ...

    async def close(self) -> None:
        """Release blob-store resources."""
        ...
