"""Idempotent worker execution kernel for distributed pipeline stages."""

from __future__ import annotations

import asyncio
import logging
from collections.abc import Awaitable, Callable
from contextlib import suppress

from sentinel_web_config import WorkerSettings
from sentinel_web_models import QueueMessage, TaskEnvelope
from sentinel_web_storage import LeaseStore, TaskQueue

logger = logging.getLogger(__name__)
TaskHandler = Callable[[TaskEnvelope], Awaitable[None]]


class WorkerRunner:
    """Consume one stage queue with leases, cancellation, and bounded retry."""

    def __init__(
        self,
        stage: str,
        queue: TaskQueue,
        leases: LeaseStore,
        settings: WorkerSettings,
        handler: TaskHandler,
        owner: str,
    ) -> None:
        """Initialize a stage worker with injected transport and handler."""
        self.stage = stage
        self.queue = queue
        self.leases = leases
        self.settings = settings
        self.handler = handler
        self.owner = owner
        self._stopped = False

    async def run_once(self) -> bool:
        """Process at most one message and return whether work was received."""
        message = await self.queue.receive(self.stage, timeout=1.0)
        if message is None:
            return False
        await self._process(message)
        return True

    async def run_forever(self) -> None:
        """Run until stop is requested."""
        while not self._stopped:
            await self.run_once()

    def stop(self) -> None:
        """Stop after the current message completes."""
        self._stopped = True

    async def _process(self, message: QueueMessage) -> None:
        envelope = message.envelope
        lease_key = f"job:{envelope.job_id}"
        acquired = await self.leases.acquire(
            lease_key,
            self.owner,
            self.settings.heartbeat_seconds * 4,
        )
        if not acquired:
            await self.queue.reject(self.stage, message.receipt, requeue=True)
            return
        heartbeat: asyncio.Task[None] | None = None
        try:
            if await self.leases.is_cancelled(envelope.job_id):
                await self.queue.acknowledge(self.stage, message.receipt)
                return
            heartbeat = asyncio.create_task(self._heartbeat(lease_key))
            handler = asyncio.create_task(self.handler(envelope))
            done, _ = await asyncio.wait(
                {handler, heartbeat},
                return_when=asyncio.FIRST_COMPLETED,
            )
            if heartbeat in done:
                handler.cancel()
                with suppress(asyncio.CancelledError):
                    await handler
                await heartbeat
            heartbeat.cancel()
            await handler
            await self.queue.acknowledge(self.stage, message.receipt)
        except asyncio.CancelledError:
            await self.queue.reject(self.stage, message.receipt, requeue=True)
            raise
        except Exception:
            retry = envelope.attempt + 1 < self.settings.max_attempts
            logger.exception(
                "Worker stage failed stage=%s job=%s attempt=%s retry=%s",
                self.stage,
                envelope.job_id,
                envelope.attempt,
                retry,
            )
            if retry:
                await asyncio.sleep(self.settings.retry_backoff_seconds * (2**envelope.attempt))
                await self.queue.publish(envelope.next_attempt())
            await self.queue.reject(self.stage, message.receipt, requeue=False)
        finally:
            if heartbeat is not None:
                heartbeat.cancel()
                with suppress(asyncio.CancelledError):
                    await heartbeat
            await self.leases.release(lease_key, self.owner)

    async def _heartbeat(self, lease_key: str) -> None:
        """Renew the active lease until message processing completes."""
        while True:
            await asyncio.sleep(self.settings.heartbeat_seconds)
            renewed = await self.leases.renew(
                lease_key,
                self.owner,
                self.settings.heartbeat_seconds * 4,
            )
            if not renewed:
                raise RuntimeError(f"Worker lost lease {lease_key}")
