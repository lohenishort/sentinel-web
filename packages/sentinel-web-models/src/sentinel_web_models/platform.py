"""Enterprise platform records and state-machine contracts."""

from __future__ import annotations

from dataclasses import dataclass, field
from datetime import UTC, datetime
from enum import StrEnum
from typing import Any
from uuid import UUID, uuid4


class Role(StrEnum):
    """Tenant-scoped authorization roles."""

    ADMIN = "admin"
    OPERATOR = "operator"
    ANALYST = "analyst"
    VIEWER = "viewer"


class CrawlJobStatus(StrEnum):
    """Durable crawl-job lifecycle states."""

    QUEUED = "queued"
    RUNNING = "running"
    CANCELLING = "cancelling"
    COMPLETED = "completed"
    FAILED = "failed"
    CANCELLED = "cancelled"


class FrontierStatus(StrEnum):
    """Durable normalized-URL frontier lifecycle."""

    PENDING = "pending"
    CLAIMED = "claimed"
    COMPLETE = "complete"
    FAILED = "failed"


class TaskStage(StrEnum):
    """Distributed pipeline task routing stages."""

    CRAWL = "crawl"
    PARSE = "parse"
    INDEX = "index"
    ANALYZE = "analyze"
    REPORT = "report"


class ArtifactKind(StrEnum):
    """Immutable artifact classifications."""

    RAW_RESPONSE = "raw_response"
    RESOURCE = "resource"
    REPORT_HTML = "report_html"
    REPORT_JSON = "report_json"
    REPORT_MARKDOWN = "report_markdown"
    PLUGIN_BUNDLE = "plugin_bundle"


_ALLOWED_JOB_TRANSITIONS: dict[CrawlJobStatus, frozenset[CrawlJobStatus]] = {
    CrawlJobStatus.QUEUED: frozenset(
        {CrawlJobStatus.RUNNING, CrawlJobStatus.CANCELLED, CrawlJobStatus.FAILED}
    ),
    CrawlJobStatus.RUNNING: frozenset(
        {
            CrawlJobStatus.CANCELLING,
            CrawlJobStatus.COMPLETED,
            CrawlJobStatus.FAILED,
        }
    ),
    CrawlJobStatus.CANCELLING: frozenset({CrawlJobStatus.CANCELLED, CrawlJobStatus.FAILED}),
    CrawlJobStatus.COMPLETED: frozenset(),
    CrawlJobStatus.FAILED: frozenset({CrawlJobStatus.QUEUED}),
    CrawlJobStatus.CANCELLED: frozenset({CrawlJobStatus.QUEUED}),
}


def utc_now() -> datetime:
    """Return a timezone-aware UTC timestamp."""
    return datetime.now(UTC)


@dataclass(frozen=True, slots=True)
class Organization:
    """Top-level tenant boundary."""

    name: str
    slug: str
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=utc_now)
    active: bool = True


@dataclass(frozen=True, slots=True)
class User:
    """Authenticated human or service principal."""

    subject: str
    email: str
    id: UUID = field(default_factory=uuid4)
    display_name: str = ""
    created_at: datetime = field(default_factory=utc_now)
    active: bool = True


@dataclass(frozen=True, slots=True)
class Membership:
    """A user's role within one organization."""

    tenant_id: UUID
    user_id: UUID
    role: Role
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=utc_now)


@dataclass(frozen=True, slots=True)
class Site:
    """A tenant-owned website crawl target."""

    tenant_id: UUID
    name: str
    seed_url: str
    normalized_url: str
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=utc_now)
    active: bool = True


@dataclass(frozen=True, slots=True)
class CrawlJob:
    """Durable, idempotent crawl-and-analysis job."""

    tenant_id: UUID
    site_id: UUID
    idempotency_key: str
    id: UUID = field(default_factory=uuid4)
    status: CrawlJobStatus = CrawlJobStatus.QUEUED
    version: int = 0
    requested_by: UUID | None = None
    config: dict[str, Any] = field(default_factory=dict)
    created_at: datetime = field(default_factory=utc_now)
    started_at: datetime | None = None
    finished_at: datetime | None = None
    pages_crawled: int = 0
    findings_count: int = 0
    error_summary: str | None = None

    def transition(self, status: CrawlJobStatus, *, now: datetime | None = None) -> "CrawlJob":
        """Return a copy moved through a valid lifecycle transition."""
        if status not in _ALLOWED_JOB_TRANSITIONS[self.status]:
            raise ValueError(f"Invalid crawl-job transition: {self.status} -> {status}")
        timestamp = utc_now() if now is None else now
        values = {field_name: getattr(self, field_name) for field_name in self.__dataclass_fields__}
        values["status"] = status
        values["version"] = self.version + 1
        if status is CrawlJobStatus.RUNNING:
            values["started_at"] = timestamp
            values["finished_at"] = None
        elif status in {
            CrawlJobStatus.COMPLETED,
            CrawlJobStatus.FAILED,
            CrawlJobStatus.CANCELLED,
        }:
            values["finished_at"] = timestamp
        elif status is CrawlJobStatus.QUEUED:
            values["started_at"] = None
            values["finished_at"] = None
            values["error_summary"] = None
        return CrawlJob(**values)


@dataclass(frozen=True, slots=True)
class FrontierEntry:
    """Tenant-scoped durable crawl frontier record."""

    tenant_id: UUID
    job_id: UUID
    normalized_url: str
    depth: int
    id: UUID = field(default_factory=uuid4)
    status: FrontierStatus = FrontierStatus.PENDING
    discovered_from: str | None = None
    attempts: int = 0
    etag: str | None = None
    last_modified: str | None = None
    claimed_by: str | None = None
    lease_expires_at: datetime | None = None
    last_error: str | None = None
    created_at: datetime = field(default_factory=utc_now)
    updated_at: datetime = field(default_factory=utc_now)


@dataclass(frozen=True, slots=True)
class TaskEnvelope:
    """Versioned message passed between distributed pipeline stages."""

    tenant_id: UUID
    job_id: UUID
    stage: TaskStage
    idempotency_key: str
    payload: dict[str, Any]
    id: UUID = field(default_factory=uuid4)
    schema_version: int = 1
    attempt: int = 0
    traceparent: str | None = None
    created_at: datetime = field(default_factory=utc_now)

    def next_attempt(self) -> "TaskEnvelope":
        """Return a retry envelope without changing its idempotency identity."""
        return TaskEnvelope(
            tenant_id=self.tenant_id,
            job_id=self.job_id,
            stage=self.stage,
            idempotency_key=self.idempotency_key,
            payload=dict(self.payload),
            id=self.id,
            schema_version=self.schema_version,
            attempt=self.attempt + 1,
            traceparent=self.traceparent,
            created_at=self.created_at,
        )


@dataclass(frozen=True, slots=True)
class QueueMessage:
    """A received task plus the adapter-specific acknowledgement receipt."""

    receipt: str
    envelope: TaskEnvelope


@dataclass(frozen=True, slots=True)
class StoredBlob:
    """Adapter-neutral result of an immutable blob write."""

    object_key: str
    sha256: str
    size_bytes: int
    content_type: str
    encryption: str | None = None


@dataclass(frozen=True, slots=True)
class Artifact:
    """Metadata for immutable content stored outside the relational database."""

    tenant_id: UUID
    job_id: UUID
    kind: ArtifactKind
    object_key: str
    sha256: str
    size_bytes: int
    content_type: str
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=utc_now)
    encryption: str | None = None
    retention_until: datetime | None = None


@dataclass(frozen=True, slots=True)
class ApiKeyRecord:
    """Stored metadata for a hashed tenant API key."""

    tenant_id: UUID
    name: str
    key_hash: bytes
    prefix: str
    role: Role
    id: UUID = field(default_factory=uuid4)
    created_at: datetime = field(default_factory=utc_now)
    expires_at: datetime | None = None
    revoked_at: datetime | None = None


@dataclass(frozen=True, slots=True)
class AuditEvent:
    """Append-only, tenant-scoped hash-chained audit event."""

    tenant_id: UUID
    action: str
    resource_type: str
    resource_id: str
    actor_id: UUID | None
    payload: dict[str, Any]
    previous_hash: str
    event_hash: str
    id: UUID = field(default_factory=uuid4)
    occurred_at: datetime = field(default_factory=utc_now)
    request_id: str | None = None
