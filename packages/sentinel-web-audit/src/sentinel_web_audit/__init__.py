"""Append-only tamper-evident audit events for Sentinel Web."""

from .chain import (
    GENESIS_HASH,
    AuditChainError,
    create_audit_event,
    verify_audit_chain,
)
from .service import AuditService

__all__ = [
    "GENESIS_HASH",
    "AuditChainError",
    "AuditService",
    "create_audit_event",
    "verify_audit_chain",
]
