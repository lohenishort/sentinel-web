"""SQLAlchemy table definitions for enterprise platform state."""

from __future__ import annotations

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    LargeBinary,
    MetaData,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID

metadata = MetaData()

organizations = Table(
    "organizations",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("name", String(200), nullable=False),
    Column("slug", String(100), nullable=False, unique=True),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("active", Boolean, nullable=False, default=True),
)

users = Table(
    "users",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("subject", String(500), nullable=False, unique=True),
    Column("email", String(320), nullable=False),
    Column("display_name", String(200), nullable=False, default=""),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("active", Boolean, nullable=False, default=True),
)

memberships = Table(
    "memberships",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("tenant_id", UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False),
    Column("user_id", UUID(as_uuid=True), ForeignKey("users.id"), nullable=False),
    Column("role", String(30), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("tenant_id", "user_id", name="uq_memberships_tenant_user"),
)

sites = Table(
    "sites",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("tenant_id", UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False),
    Column("name", String(200), nullable=False),
    Column("seed_url", Text, nullable=False),
    Column("normalized_url", Text, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("active", Boolean, nullable=False, default=True),
    UniqueConstraint("tenant_id", "normalized_url", name="uq_sites_tenant_url"),
)

crawl_jobs = Table(
    "crawl_jobs",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("tenant_id", UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False),
    Column("site_id", UUID(as_uuid=True), ForeignKey("sites.id"), nullable=False),
    Column("idempotency_key", String(200), nullable=False),
    Column("status", String(30), nullable=False),
    Column("version", Integer, nullable=False, default=0),
    Column("requested_by", UUID(as_uuid=True), ForeignKey("users.id")),
    Column("config", JSON, nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("started_at", DateTime(timezone=True)),
    Column("finished_at", DateTime(timezone=True)),
    Column("pages_crawled", Integer, nullable=False, default=0),
    Column("findings_count", Integer, nullable=False, default=0),
    Column("error_summary", Text),
    UniqueConstraint("tenant_id", "id", name="uq_jobs_tenant_id"),
    UniqueConstraint("tenant_id", "idempotency_key", name="uq_jobs_tenant_idempotency"),
    CheckConstraint("version >= 0", name="ck_jobs_version_nonnegative"),
    CheckConstraint("pages_crawled >= 0", name="ck_jobs_pages_nonnegative"),
    CheckConstraint("findings_count >= 0", name="ck_jobs_findings_nonnegative"),
)
Index("ix_jobs_tenant_created", crawl_jobs.c.tenant_id, crawl_jobs.c.created_at.desc())
Index("ix_jobs_tenant_status", crawl_jobs.c.tenant_id, crawl_jobs.c.status)

artifacts = Table(
    "artifacts",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("tenant_id", UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False),
    Column("job_id", UUID(as_uuid=True), ForeignKey("crawl_jobs.id"), nullable=False),
    Column("kind", String(40), nullable=False),
    Column("object_key", Text, nullable=False),
    Column("sha256", String(64), nullable=False),
    Column("size_bytes", Integer, nullable=False),
    Column("content_type", String(255), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("encryption", String(100)),
    Column("retention_until", DateTime(timezone=True)),
    UniqueConstraint("tenant_id", "object_key", name="uq_artifacts_tenant_key"),
    CheckConstraint("size_bytes >= 0", name="ck_artifacts_size_nonnegative"),
)
Index("ix_artifacts_tenant_job", artifacts.c.tenant_id, artifacts.c.job_id)

api_keys = Table(
    "api_keys",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("tenant_id", UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False),
    Column("name", String(200), nullable=False),
    Column("key_hash", LargeBinary, nullable=False),
    Column("prefix", String(20), nullable=False),
    Column("role", String(30), nullable=False),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("expires_at", DateTime(timezone=True)),
    Column("revoked_at", DateTime(timezone=True)),
    UniqueConstraint("tenant_id", "prefix", name="uq_api_keys_tenant_prefix"),
)

audit_events = Table(
    "audit_events",
    metadata,
    Column("id", UUID(as_uuid=True), primary_key=True),
    Column("tenant_id", UUID(as_uuid=True), ForeignKey("organizations.id"), nullable=False),
    Column("action", String(200), nullable=False),
    Column("resource_type", String(100), nullable=False),
    Column("resource_id", String(200), nullable=False),
    Column("actor_id", UUID(as_uuid=True), ForeignKey("users.id")),
    Column("payload", JSON, nullable=False),
    Column("previous_hash", String(64), nullable=False),
    Column("event_hash", String(64), nullable=False),
    Column("occurred_at", DateTime(timezone=True), nullable=False),
    Column("request_id", String(200)),
    UniqueConstraint("tenant_id", "event_hash", name="uq_audit_tenant_hash"),
)
Index("ix_audit_tenant_time", audit_events.c.tenant_id, audit_events.c.occurred_at)
