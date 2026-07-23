"""Durable URL-frontier scheduling contracts and normalization helpers."""

from __future__ import annotations

from dataclasses import replace
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sentinel_web_models import FrontierEntry, FrontierStatus


class Frontier:
    """In-memory frontier adapter with durable-adapter-compatible semantics."""

    def __init__(self, *, max_depth: int, max_pages: int) -> None:
        """Initialize bounded URL scheduling state."""
        if max_depth < 0 or max_pages < 1:
            raise ValueError("Frontier bounds must be positive")
        self.max_depth = max_depth
        self.max_pages = max_pages
        self._entries: dict[tuple[UUID, UUID, str], FrontierEntry] = {}

    def enqueue(
        self,
        tenant_id: UUID,
        job_id: UUID,
        url: str,
        *,
        depth: int,
        discovered_from: str | None = None,
    ) -> FrontierEntry | None:
        """Add a normalized URL once when it is within crawl bounds."""
        normalized = normalize_frontier_url(url)
        if depth < 0 or depth > self.max_depth:
            return None
        key = (tenant_id, job_id, normalized)
        if key in self._entries:
            return None
        if self._job_count(job_id, tenant_id) >= self.max_pages:
            return None
        entry = FrontierEntry(
            tenant_id=tenant_id,
            job_id=job_id,
            normalized_url=normalized,
            depth=depth,
            discovered_from=discovered_from,
        )
        self._entries[key] = entry
        return entry

    def claim(
        self,
        tenant_id: UUID,
        job_id: UUID,
        *,
        worker_id: str,
        lease_seconds: int,
        now: datetime | None = None,
    ) -> FrontierEntry | None:
        """Claim the shallowest pending or expired entry."""
        timestamp = datetime.now(UTC) if now is None else now
        candidates = [
            entry
            for entry in self._entries.values()
            if entry.tenant_id == tenant_id
            and entry.job_id == job_id
            and (
                entry.status is FrontierStatus.PENDING
                or (
                    entry.status is FrontierStatus.CLAIMED
                    and entry.lease_expires_at is not None
                    and entry.lease_expires_at <= timestamp
                )
            )
        ]
        if not candidates:
            return None
        entry = min(candidates, key=lambda item: (item.depth, item.created_at, item.id.hex))
        claimed = replace(
            entry,
            status=FrontierStatus.CLAIMED,
            claimed_by=worker_id,
            lease_expires_at=timestamp + timedelta(seconds=lease_seconds),
            attempts=entry.attempts + 1,
            updated_at=timestamp,
        )
        self._entries[(tenant_id, job_id, entry.normalized_url)] = claimed
        return claimed

    def complete(
        self,
        entry: FrontierEntry,
        *,
        etag: str | None = None,
        last_modified: str | None = None,
    ) -> FrontierEntry:
        """Mark a claimed URL complete and retain conditional-fetch metadata."""
        return self._update(
            entry,
            status=FrontierStatus.COMPLETE,
            etag=etag,
            last_modified=last_modified,
            claimed_by=None,
            lease_expires_at=None,
        )

    def fail(self, entry: FrontierEntry, error: str) -> FrontierEntry:
        """Mark a URL failed while retaining retry and diagnostic state."""
        if not error.strip():
            raise ValueError("Frontier error must not be empty")
        return self._update(
            entry,
            status=FrontierStatus.FAILED,
            last_error=error[:2000],
            claimed_by=None,
            lease_expires_at=None,
        )

    def get(self, tenant_id: UUID, job_id: UUID, url: str) -> FrontierEntry | None:
        """Look up one normalized frontier entry."""
        return self._entries.get((tenant_id, job_id, normalize_frontier_url(url)))

    def _update(self, entry: FrontierEntry, **changes: object) -> FrontierEntry:
        key = (entry.tenant_id, entry.job_id, entry.normalized_url)
        current = self._entries.get(key)
        if current is None or current.id != entry.id:
            raise KeyError("Frontier entry is no longer current")
        updated = replace(entry, updated_at=datetime.now(UTC), **changes)
        self._entries[key] = updated
        return updated

    def _job_count(self, job_id: UUID, tenant_id: UUID) -> int:
        return sum(
            entry.tenant_id == tenant_id and entry.job_id == job_id
            for entry in self._entries.values()
        )


def normalize_frontier_url(url: str) -> str:
    """Use the shared URL normalizer as the frontier identity boundary."""
    from .urls import normalize_url

    return normalize_url(url)


def conditional_headers(entry: FrontierEntry) -> dict[str, str]:
    """Build safe conditional request headers from durable frontier metadata."""
    headers: dict[str, str] = {}
    if entry.etag:
        headers["If-None-Match"] = entry.etag
    if entry.last_modified:
        headers["If-Modified-Since"] = entry.last_modified
    return headers


__all__ = ["Frontier", "conditional_headers", "normalize_frontier_url"]
