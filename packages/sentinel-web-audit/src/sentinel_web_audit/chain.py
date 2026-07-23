"""Tamper-evident tenant audit event construction and verification."""

from __future__ import annotations

import hashlib
import hmac
import json
from collections.abc import Iterable
from datetime import datetime
from typing import Any
from uuid import UUID

from sentinel_web_models import AuditEvent, utc_now

GENESIS_HASH = "0" * 64


class AuditChainError(ValueError):
    """Raised when an audit chain is malformed or has been altered."""


def create_audit_event(
    tenant_id: UUID,
    action: str,
    resource_type: str,
    resource_id: str,
    payload: dict[str, Any],
    *,
    previous_hash: str = GENESIS_HASH,
    actor_id: UUID | None = None,
    request_id: str | None = None,
    occurred_at: datetime | None = None,
    signing_key: bytes,
) -> AuditEvent:
    """Create one canonical hash-linked audit event."""
    if len(previous_hash) != 64:
        raise AuditChainError("previous_hash must be a SHA-256 hex digest")
    if not action.strip() or not resource_type.strip() or not resource_id.strip():
        raise AuditChainError("Audit action and resource identity must not be empty")
    timestamp = utc_now() if occurred_at is None else occurred_at
    unsigned = {
        "tenant_id": str(tenant_id),
        "action": action,
        "resource_type": resource_type,
        "resource_id": resource_id,
        "actor_id": str(actor_id) if actor_id else None,
        "payload": payload,
        "previous_hash": previous_hash,
        "occurred_at": timestamp.isoformat(),
        "request_id": request_id,
    }
    event_hash = _digest(unsigned, signing_key)
    return AuditEvent(
        tenant_id=tenant_id,
        action=action,
        resource_type=resource_type,
        resource_id=resource_id,
        actor_id=actor_id,
        payload=dict(payload),
        previous_hash=previous_hash,
        event_hash=event_hash,
        occurred_at=timestamp,
        request_id=request_id,
    )


def verify_audit_chain(events: Iterable[AuditEvent], *, signing_key: bytes) -> None:
    """Raise when event order, tenant scope, or any event field was altered."""
    expected_previous = GENESIS_HASH
    tenant_id: UUID | None = None
    for event in events:
        if tenant_id is None:
            tenant_id = event.tenant_id
        elif event.tenant_id != tenant_id:
            raise AuditChainError("Audit chain crosses tenant boundaries")
        if event.previous_hash != expected_previous:
            raise AuditChainError("Audit chain contains a broken previous_hash link")
        expected_hash = _digest(
            {
                "tenant_id": str(event.tenant_id),
                "action": event.action,
                "resource_type": event.resource_type,
                "resource_id": event.resource_id,
                "actor_id": str(event.actor_id) if event.actor_id else None,
                "payload": event.payload,
                "previous_hash": event.previous_hash,
                "occurred_at": event.occurred_at.isoformat(),
                "request_id": event.request_id,
            },
            signing_key,
        )
        if not hmac.compare_digest(event.event_hash, expected_hash):
            raise AuditChainError("Audit event hash verification failed")
        expected_previous = event.event_hash


def _digest(payload: dict[str, Any], signing_key: bytes) -> str:
    if not signing_key:
        raise AuditChainError("Audit signing key must not be empty")
    canonical = json.dumps(
        payload,
        sort_keys=True,
        separators=(",", ":"),
        ensure_ascii=False,
        default=str,
    ).encode()
    return hmac.new(signing_key, canonical, hashlib.sha256).hexdigest()
