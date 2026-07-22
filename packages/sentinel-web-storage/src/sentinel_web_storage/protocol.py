"""Async tenant-scoped storage, queue, lease, and blob contracts."""

from __future__ import annotations

from contextlib import AbstractAsyncContextManager
from typing import Protocol, runtime_checkable
from uuid import UUID

from sentinel_web_models import (
    Artifact,
    AuditEvent,
    CrawlJob,
    Organization,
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

    async def create_site(self, site: Site) -> Site:
        """Create a tenant-owned site."""
        ...

    async def create_job(self, job: CrawlJob) -> CrawlJob:
        """Create a durable crawl job."""
        ...

    async def update_job(self, job: CrawlJob, expected_version: int) -> CrawlJob:
        """Update a job only when its optimistic version matches."""
        ...

    async def record_artifact(self, artifact: Artifact) -> Artifact:
        """Record metadata for an immutable external artifact."""
        ...

    async def append_audit(self, event: AuditEvent) -> AuditEvent:
        """Append an immutable audit event."""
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
