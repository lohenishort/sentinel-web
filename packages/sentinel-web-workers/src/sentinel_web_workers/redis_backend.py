"""Redis Streams queue and lease implementations."""

from __future__ import annotations

import json
from uuid import UUID

from redis.asyncio import Redis
from sentinel_web_config import RedisSettings
from sentinel_web_models import QueueMessage, TaskEnvelope, TaskStage
from sentinel_web_storage import LeaseStore, TaskQueue


class RedisTaskQueue(TaskQueue):
    """Redis Streams transport with explicit message acknowledgements."""

    def __init__(self, settings: RedisSettings, client: Redis | None = None) -> None:
        """Initialize a Redis Streams task queue."""
        self.settings = settings
        self.client = client or Redis.from_url(settings.url, decode_responses=True)
        self._owns_client = client is None
        self._group = f"{settings.queue_prefix}-workers"
        self._consumer = f"worker-{id(self)}"
        self._groups_initialized: set[str] = set()

    async def publish(self, envelope: TaskEnvelope) -> str:
        """Publish a versioned task to its stage stream."""
        stream = self._stream(envelope.stage.value)
        await self._ensure_group(stream)
        return await self.client.xadd(
            stream,
            {
                "tenant_id": str(envelope.tenant_id),
                "job_id": str(envelope.job_id),
                "stage": envelope.stage.value,
                "idempotency_key": envelope.idempotency_key,
                "payload": json.dumps(envelope.payload, sort_keys=True),
                "envelope_id": str(envelope.id),
                "schema_version": str(envelope.schema_version),
                "attempt": str(envelope.attempt),
                "traceparent": envelope.traceparent or "",
            },
        )

    async def receive(self, stage: str, timeout: float = 1.0) -> QueueMessage | None:
        """Read one pending/new stream message for this consumer."""
        stream = self._stream(stage)
        await self._ensure_group(stream)
        claimed = await self.client.xautoclaim(
            stream,
            self._group,
            self._consumer,
            min_idle_time=self.settings.lease_ttl_seconds * 1000,
            start_id="0-0",
            count=1,
        )
        messages = claimed[1]
        if not messages:
            result = await self.client.xreadgroup(
                self._group,
                self._consumer,
                {stream: ">"},
                count=1,
                block=max(1, int(timeout * 1000)),
            )
            if not result:
                return None
            _, messages = result[0]
        receipt, fields = messages[0]
        envelope = TaskEnvelope(
            tenant_id=UUID(fields["tenant_id"]),
            job_id=UUID(fields["job_id"]),
            stage=TaskStage(stage),
            idempotency_key=fields["idempotency_key"],
            payload=json.loads(fields["payload"]),
            id=UUID(fields["envelope_id"]),
            schema_version=int(fields["schema_version"]),
            attempt=int(fields["attempt"]),
            traceparent=fields.get("traceparent") or None,
        )
        return QueueMessage(receipt=receipt, envelope=envelope)

    async def acknowledge(self, stage: str, message_id: str) -> None:
        """Acknowledge a message after durable work commits."""
        await self.client.xack(self._stream(stage), self._group, message_id)

    async def reject(self, stage: str, message_id: str, *, requeue: bool) -> None:
        """Acknowledge permanent failures or leave retryable messages pending."""
        if not requeue:
            await self.acknowledge(stage, message_id)

    async def close(self) -> None:
        """Close an internally owned Redis client."""
        if self._owns_client:
            await self.client.aclose()

    def _stream(self, stage: str) -> str:
        return f"{self.settings.queue_prefix}:tasks:{stage}"

    async def _ensure_group(self, stream: str) -> None:
        if stream in self._groups_initialized:
            return
        try:
            await self.client.xgroup_create(stream, self._group, id="0", mkstream=True)
        except Exception as exc:  # Redis returns BUSYGROUP for already initialized streams.
            if "BUSYGROUP" not in str(exc):
                raise
        self._groups_initialized.add(stream)


class RedisLeaseStore(LeaseStore):
    """Redis lease and cancellation keys with owner-safe release."""

    def __init__(self, settings: RedisSettings, client: Redis | None = None) -> None:
        """Initialize the Redis lease and cancellation adapter."""
        self.settings = settings
        self.client = client or Redis.from_url(settings.url, decode_responses=True)
        self._owns_client = client is None

    async def acquire(self, key: str, owner: str, ttl_seconds: int) -> bool:
        """Acquire a lease only when no current owner exists."""
        return bool(await self.client.set(self._lease_key(key), owner, nx=True, ex=ttl_seconds))

    async def renew(self, key: str, owner: str, ttl_seconds: int) -> bool:
        """Atomically renew only when the caller still owns the lease."""
        script = """
        if redis.call('get', KEYS[1]) == ARGV[1] then
            return redis.call('expire', KEYS[1], ARGV[2])
        end
        return 0
        """
        return bool(await self.client.eval(script, 1, self._lease_key(key), owner, ttl_seconds))

    async def release(self, key: str, owner: str) -> None:
        """Atomically release only an owner-matching lease."""
        script = """
        if redis.call('get', KEYS[1]) == ARGV[1] then
            return redis.call('del', KEYS[1])
        end
        return 0
        """
        await self.client.eval(script, 1, self._lease_key(key), owner)

    async def is_cancelled(self, job_id: UUID) -> bool:
        """Read a cancellation request."""
        return bool(await self.client.exists(self._cancel_key(job_id)))

    async def request_cancellation(self, job_id: UUID) -> None:
        """Set a cancellation request with a bounded retention period."""
        await self.client.set(self._cancel_key(job_id), "1", ex=86_400)

    async def close(self) -> None:
        """Close an internally owned Redis client."""
        if self._owns_client:
            await self.client.aclose()

    def _lease_key(self, key: str) -> str:
        return f"{self.settings.queue_prefix}:lease:{key}"

    def _cancel_key(self, job_id: UUID) -> str:
        return f"{self.settings.queue_prefix}:cancel:{job_id}"
