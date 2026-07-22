"""Async tenant-scoped storage, queue, lease, and blob contracts."""

from __future__ import annotations

from collections.abc import AsyncContextManager, AsyncIterator
from contextlib import abstractmethod
from typing import Protocol, runtime_checkable
from uuid import UUID

from sentinel_web_models import (
    Artifact,
    AuditEvent,
    CrawlJob,
    QueueMessage,
    StoredBlob,
    Organization,
    Site,
    TaskEnvelope,
    User,
)


@runtime_checkable
class StorageTransaction(Protocol):
    """Unit-of-work operations that commit atomically."""

    async def create_site(self, site: Site) -> Site: ...

    async def create_job(self, job: CrawlJob) -> CrawlJob: ...

    async def update_job(self, job: CrawlJob, expected_version: int) -> CrawlJob: ...

    async def record_artifact(self, artifact: Artifact) -> Artifact: ...

    async def append_audit(self, event: AuditEvent) -> AuditEvent: ...


@runtime_checkable
class StorageBackend(Protocol):
    """Tenant-aware async repository boundary for all pipeline services."""

    async def healthcheck(self) -> None: ...

    async def get_organization(self, tenant_id: UUID) -> Organization | None: ...

    async def get_user(self, user_id: UUID) -> User | None: ...

    async def get_site(self, tenant_id: UUID, site_id: UUID) -> Site | None: ...

    async def get_job(self, tenant_id: UUID, job_id: UUID) -> CrawlJob | None: ...

    async def get_job_by_idempotency(
        self, tenant_id: UUID, idempotency_key: str
    ) -> CrawlJob | None: ...

    async def list_jobs(
        self,
        tenant_id: UUID,
        *,
        cursor: str | None = None,
        limit: int = 50,
    ) -> list[CrawlJob]: ...

    def transaction(self) -> AsyncContextManager[StorageTransaction]: ...

    async def close(self) -> None: ...


@runtime_checkable
class TaskQueue(Protocol):
    """Durable-delivery queue abstraction used by workers."""

    async def publish(self, envelope: TaskEnvelope) -> str: ...

    async def receive(self, stage: str, timeout: float = 1.0) -> QueueMessage | None: ...

    async def acknowledge(self, message_id: str) -> None: ...

    async def reject(self, message_id: str, *, requeue: bool) -> None: ...

    async def close(self) -> None: ...


@runtime_checkable
class LeaseStore(Protocol):
    """Distributed lease and cancellation contract."""

    async def acquire(self, key: str, owner: str, ttl_seconds: int) -> bool: ...

    async def renew(self, key: str, owner: str, ttl_seconds: int) -> bool: ...

    async def release(self, key: str, owner: str) -> None: ...

    async def is_cancelled(self, job_id: UUID) -> bool: ...

    async def request_cancellation(self, job_id: UUID) -> None: ...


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
    ) -> StoredBlob: ...

    async def get(self, tenant_id: UUID, key: str) -> bytes: ...

    async def delete(self, tenant_id: UUID, key: str) -> None: ...

    async def close(self) -> None: ...
