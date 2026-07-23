"""Transactional audit append service."""

from __future__ import annotations

from typing import Any
from uuid import UUID

from sentinel_web_storage import StorageBackend

from .chain import GENESIS_HASH, create_audit_event


class AuditService:
    """Serialize and persist tenant hash chains transactionally."""

    def __init__(self, storage: StorageBackend, signing_key: bytes) -> None:
        """Initialize with durable storage and a process-boundary secret."""
        if not signing_key:
            raise ValueError("Audit signing key must not be empty")
        self.storage = storage
        self.signing_key = signing_key

    async def record(
        self,
        tenant_id: UUID,
        action: str,
        resource_type: str,
        resource_id: str,
        payload: dict[str, Any],
        *,
        actor_id: UUID | None = None,
        request_id: str | None = None,
    ) -> None:
        """Append one event after locking and reading the current tenant tail."""
        async with self.storage.transaction() as transaction:
            await transaction.acquire_audit_lock(tenant_id)
            latest = await transaction.get_latest_audit_event(tenant_id)
            event = create_audit_event(
                tenant_id,
                action,
                resource_type,
                resource_id,
                payload,
                previous_hash=latest.event_hash if latest else GENESIS_HASH,
                actor_id=actor_id,
                request_id=request_id,
                signing_key=self.signing_key,
            )
            await transaction.append_audit(event)
