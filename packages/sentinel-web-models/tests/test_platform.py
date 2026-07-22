from uuid import uuid4

import pytest
from sentinel_web_models import (
    CrawlJob,
    CrawlJobStatus,
    Organization,
    Role,
    Site,
    TaskEnvelope,
    TaskStage,
)


def make_job() -> CrawlJob:
    tenant_id = uuid4()
    site = Site(
        tenant_id=tenant_id,
        name="Example",
        seed_url="https://example.com",
        normalized_url="https://example.com/",
    )
    return CrawlJob(
        tenant_id=tenant_id,
        site_id=site.id,
        idempotency_key="request-1",
    )


def test_job_state_machine_accepts_valid_transitions() -> None:
    job = make_job()
    running = job.transition(CrawlJobStatus.RUNNING)
    completed = running.transition(CrawlJobStatus.COMPLETED)

    assert running.status is CrawlJobStatus.RUNNING
    assert completed.status is CrawlJobStatus.COMPLETED
    assert completed.version == 2
    assert completed.finished_at is not None


def test_job_state_machine_rejects_invalid_transitions() -> None:
    with pytest.raises(ValueError, match="Invalid crawl-job transition"):
        make_job().transition(CrawlJobStatus.COMPLETED)


def test_task_retry_preserves_idempotency_and_increments_attempt() -> None:
    job = make_job()
    envelope = TaskEnvelope(
        tenant_id=job.tenant_id,
        job_id=job.id,
        stage=TaskStage.CRAWL,
        idempotency_key="task-1",
        payload={"url": "https://example.com"},
    )
    retry = envelope.next_attempt()

    assert retry.id == envelope.id
    assert retry.idempotency_key == envelope.idempotency_key
    assert retry.attempt == 1
    assert retry.payload == envelope.payload


def test_enterprise_records_are_tenant_scoped() -> None:
    organization = Organization(name="Acme", slug="acme")
    site = Site(
        tenant_id=organization.id,
        name="Site",
        seed_url="https://example.com",
        normalized_url="https://example.com/",
    )

    assert site.tenant_id == organization.id
    assert Role.ADMIN.value == "admin"
