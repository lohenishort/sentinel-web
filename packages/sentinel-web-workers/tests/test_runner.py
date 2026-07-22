from uuid import uuid4

import pytest
from sentinel_web_config import WorkerSettings
from sentinel_web_models import QueueMessage, TaskEnvelope, TaskStage
from sentinel_web_workers import WorkerRunner


class FakeQueue:
    def __init__(self, message: QueueMessage | None) -> None:
        """Initialize a deterministic in-memory task queue."""
        self.message = message
        self.acked = []
        self.rejected = []
        self.published = []

    async def receive(self, stage: str, timeout: float = 1.0):
        message, self.message = self.message, None
        return message

    async def acknowledge(self, stage: str, receipt: str) -> None:
        self.acked.append((stage, receipt))

    async def reject(self, stage: str, receipt: str, *, requeue: bool) -> None:
        self.rejected.append((stage, receipt, requeue))

    async def publish(self, envelope: TaskEnvelope) -> str:
        self.published.append(envelope)
        return str(envelope.id)

    async def close(self) -> None: ...


class FakeLeases:
    def __init__(self, *, acquired: bool = True, cancelled: bool = False) -> None:
        """Initialize deterministic lease and cancellation behavior."""
        self.acquired = acquired
        self.cancelled = cancelled
        self.released = []

    async def acquire(self, key: str, owner: str, ttl_seconds: int) -> bool:
        return self.acquired

    async def renew(self, key: str, owner: str, ttl_seconds: int) -> bool:
        return True

    async def release(self, key: str, owner: str) -> None:
        self.released.append((key, owner))

    async def is_cancelled(self, job_id) -> bool:
        return self.cancelled

    async def request_cancellation(self, job_id) -> None:
        self.cancelled = True


def make_message(attempt: int = 0) -> QueueMessage:
    envelope = TaskEnvelope(
        tenant_id=uuid4(),
        job_id=uuid4(),
        stage=TaskStage.CRAWL,
        idempotency_key="task-1",
        payload={"url": "https://example.com"},
        attempt=attempt,
    )
    return QueueMessage(receipt="receipt-1", envelope=envelope)


@pytest.mark.asyncio
async def test_runner_acknowledges_only_after_success() -> None:
    queue = FakeQueue(make_message())
    leases = FakeLeases()
    handled = []

    async def handler(envelope: TaskEnvelope) -> None:
        assert queue.acked == []
        handled.append(envelope)

    runner = WorkerRunner(
        "crawl", queue, leases, WorkerSettings(retry_backoff_seconds=0.001), handler, "w1"
    )

    assert await runner.run_once() is True
    assert len(handled) == 1
    assert queue.acked == [("crawl", "receipt-1")]
    assert leases.released


@pytest.mark.asyncio
async def test_runner_republishes_bounded_retry() -> None:
    queue = FakeQueue(make_message())
    leases = FakeLeases()

    async def handler(envelope: TaskEnvelope) -> None:
        raise RuntimeError("transient")

    runner = WorkerRunner(
        "crawl",
        queue,
        leases,
        WorkerSettings(max_attempts=2, retry_backoff_seconds=0.001),
        handler,
        "w1",
    )

    await runner.run_once()
    assert queue.published[0].attempt == 1
    assert queue.rejected == [("crawl", "receipt-1", False)]


@pytest.mark.asyncio
async def test_runner_stops_retrying_at_max_attempts() -> None:
    queue = FakeQueue(make_message(attempt=1))
    leases = FakeLeases()

    async def handler(envelope: TaskEnvelope) -> None:
        raise RuntimeError("permanent")

    runner = WorkerRunner(
        "crawl",
        queue,
        leases,
        WorkerSettings(max_attempts=2, retry_backoff_seconds=0.001),
        handler,
        "w1",
    )

    await runner.run_once()
    assert queue.published == []
    assert queue.rejected == [("crawl", "receipt-1", False)]


@pytest.mark.asyncio
async def test_runner_acknowledges_cancelled_job_without_running_handler() -> None:
    queue = FakeQueue(make_message())
    leases = FakeLeases(cancelled=True)
    called = False

    async def handler(envelope: TaskEnvelope) -> None:
        nonlocal called
        called = True

    runner = WorkerRunner(
        "crawl", queue, leases, WorkerSettings(retry_backoff_seconds=0.001), handler, "w1"
    )

    await runner.run_once()
    assert called is False
    assert queue.acked == [("crawl", "receipt-1")]


@pytest.mark.asyncio
async def test_runner_leaves_message_pending_when_lease_is_busy() -> None:
    queue = FakeQueue(make_message())
    leases = FakeLeases(acquired=False)

    async def handler(envelope: TaskEnvelope) -> None:
        pytest.fail("handler must not run without a lease")

    runner = WorkerRunner(
        "crawl", queue, leases, WorkerSettings(retry_backoff_seconds=0.001), handler, "w1"
    )

    await runner.run_once()
    assert queue.rejected == [("crawl", "receipt-1", True)]
