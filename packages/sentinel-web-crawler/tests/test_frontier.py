from datetime import UTC, datetime, timedelta
from uuid import uuid4

from sentinel_web_crawler import Frontier, conditional_headers
from sentinel_web_models import FrontierStatus


def test_frontier_respects_depth_and_page_limits() -> None:
    frontier = Frontier(max_depth=1, max_pages=3)
    tenant_id = uuid4()
    job_id = uuid4()

    assert frontier.enqueue(tenant_id, job_id, "https://a.com/", depth=0)
    assert frontier.enqueue(tenant_id, job_id, "https://a.com/b", depth=1)
    assert frontier.enqueue(tenant_id, job_id, "https://a.com/too-deep", depth=2) is None
    assert frontier.enqueue(tenant_id, job_id, "https://a.com/c", depth=1)
    assert frontier.enqueue(tenant_id, job_id, "https://a.com/too-many", depth=1) is None


def test_frontier_allows_claiming_pending_or_expired_leases() -> None:
    frontier = Frontier(max_depth=3, max_pages=10)
    tenant_id = uuid4()
    job_id = uuid4()
    now = datetime.now(UTC)

    first = frontier.enqueue(tenant_id, job_id, "https://a.com/", depth=0)
    assert first
    claimed = frontier.claim(tenant_id, job_id, worker_id="w1", lease_seconds=10, now=now)
    assert claimed
    assert claimed.status is FrontierStatus.CLAIMED

    assert frontier.claim(tenant_id, job_id, worker_id="w2", lease_seconds=10, now=now) is None
    assert frontier.claim(
        tenant_id,
        job_id,
        worker_id="w2",
        lease_seconds=10,
        now=now + timedelta(seconds=11),
    )


def test_frontier_generates_conditional_headers() -> None:
    frontier = Frontier(max_depth=2, max_pages=5)
    tenant_id = uuid4()
    job_id = uuid4()
    entry = frontier.enqueue(tenant_id, job_id, "https://a.com/", depth=0)
    assert entry

    assert conditional_headers(entry) == {}
    completed = frontier.complete(entry, etag="etag-1", last_modified="mon")
    assert conditional_headers(completed) == {
        "If-None-Match": "etag-1",
        "If-Modified-Since": "mon",
    }
