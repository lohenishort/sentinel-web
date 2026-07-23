from dataclasses import replace
from uuid import uuid4

import pytest
from sentinel_web_audit import (
    GENESIS_HASH,
    AuditChainError,
    create_audit_event,
    verify_audit_chain,
)


def test_audit_events_form_verifiable_tenant_chain() -> None:
    tenant_id = uuid4()
    first = create_audit_event(
        tenant_id,
        "site.created",
        "site",
        "site-1",
        {"name": "Example"},
        signing_key=b"audit-test-key",
    )
    second = create_audit_event(
        tenant_id,
        "job.created",
        "crawl_job",
        "job-1",
        {"site_id": "site-1"},
        previous_hash=first.event_hash,
        signing_key=b"audit-test-key",
    )

    assert first.previous_hash == GENESIS_HASH
    verify_audit_chain([first, second], signing_key=b"audit-test-key")


def test_tampered_audit_payload_is_detected() -> None:
    event = create_audit_event(
        uuid4(),
        "report.read",
        "report",
        "report-1",
        {"format": "html"},
        signing_key=b"audit-test-key",
    )

    with pytest.raises(AuditChainError, match="verification failed"):
        verify_audit_chain(
            [replace(event, payload={"format": "json"})],
            signing_key=b"audit-test-key",
        )


def test_cross_tenant_chain_is_rejected() -> None:
    first = create_audit_event(
        uuid4(),
        "a",
        "resource",
        "1",
        {},
        signing_key=b"audit-test-key",
    )
    second = create_audit_event(
        uuid4(),
        "b",
        "resource",
        "2",
        {},
        previous_hash=first.event_hash,
        signing_key=b"audit-test-key",
    )

    with pytest.raises(AuditChainError, match="tenant"):
        verify_audit_chain([first, second], signing_key=b"audit-test-key")
