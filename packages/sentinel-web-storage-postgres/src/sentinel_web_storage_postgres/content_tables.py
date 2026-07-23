"""Tenant-scoped indexed content tables for the distributed pipeline."""

from sqlalchemy import (
    JSON,
    Boolean,
    CheckConstraint,
    Column,
    DateTime,
    ForeignKeyConstraint,
    Index,
    Integer,
    String,
    Table,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import UUID

from .tables import metadata

crawl_frontier = Table(
    "crawl_frontier",
    metadata,
    Column("id", UUID(as_uuid=True), nullable=False),
    Column("tenant_id", UUID(as_uuid=True), nullable=False),
    Column("job_id", UUID(as_uuid=True), nullable=False),
    Column("normalized_url", Text, nullable=False),
    Column("depth", Integer, nullable=False),
    Column("status", String(30), nullable=False),
    Column("discovered_from", Text),
    Column("attempts", Integer, nullable=False),
    Column("etag", Text),
    Column("last_modified", Text),
    Column("claimed_by", String(200)),
    Column("lease_expires_at", DateTime(timezone=True)),
    Column("last_error", Text),
    Column("created_at", DateTime(timezone=True), nullable=False),
    Column("updated_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("tenant_id", "id", name="uq_frontier_tenant_id"),
    UniqueConstraint(
        "tenant_id",
        "job_id",
        "normalized_url",
        name="uq_frontier_tenant_job_url",
    ),
    ForeignKeyConstraint(
        ["tenant_id", "job_id"],
        ["crawl_jobs.tenant_id", "crawl_jobs.id"],
        name="fk_frontier_tenant_job",
        ondelete="CASCADE",
    ),
    CheckConstraint("depth >= 0", name="ck_frontier_depth_nonnegative"),
    CheckConstraint("attempts >= 0", name="ck_frontier_attempts_nonnegative"),
)
Index(
    "ix_frontier_tenant_job_status",
    crawl_frontier.c.tenant_id,
    crawl_frontier.c.job_id,
    crawl_frontier.c.status,
    crawl_frontier.c.depth,
)

pages = Table(
    "pages",
    metadata,
    Column("id", UUID(as_uuid=True), nullable=False),
    Column("tenant_id", UUID(as_uuid=True), nullable=False),
    Column("job_id", UUID(as_uuid=True), nullable=False),
    Column("url", Text, nullable=False),
    Column("normalized_url", Text, nullable=False),
    Column("title", Text),
    Column("description", Text),
    Column("headers", JSON, nullable=False),
    Column("visible_text", Text),
    Column("dom_hash", String(64)),
    Column("page_hash", String(64)),
    Column("http_status", Integer),
    Column("content_type", String(255)),
    Column("depth", Integer, nullable=False),
    Column("raw_artifact_key", Text),
    Column("document_artifact_key", Text, nullable=False),
    Column("crawled_at", DateTime(timezone=True), nullable=False),
    Column("error", Text),
    UniqueConstraint("tenant_id", "id", name="uq_pages_tenant_id"),
    UniqueConstraint(
        "tenant_id",
        "job_id",
        "normalized_url",
        name="uq_pages_tenant_job_url",
    ),
    ForeignKeyConstraint(
        ["tenant_id", "job_id"],
        ["crawl_jobs.tenant_id", "crawl_jobs.id"],
        name="fk_pages_tenant_job",
        ondelete="CASCADE",
    ),
)
Index("ix_pages_tenant_normalized_url", pages.c.tenant_id, pages.c.normalized_url)
Index("ix_pages_tenant_job", pages.c.tenant_id, pages.c.job_id)

links = Table(
    "links",
    metadata,
    Column("id", UUID(as_uuid=True), nullable=False),
    Column("tenant_id", UUID(as_uuid=True), nullable=False),
    Column("page_id", UUID(as_uuid=True), nullable=False),
    Column("position", Integer, nullable=False),
    Column("target_url", Text, nullable=False),
    Column("link_type", String(30), nullable=False),
    Column("anchor_text", Text),
    Column("rel_attributes", Text),
    Column("is_broken", Boolean, nullable=False),
    UniqueConstraint("tenant_id", "id", name="uq_links_tenant_id"),
    UniqueConstraint("tenant_id", "page_id", "position", name="uq_links_tenant_page_position"),
    ForeignKeyConstraint(
        ["tenant_id", "page_id"],
        ["pages.tenant_id", "pages.id"],
        name="fk_links_tenant_page",
        ondelete="CASCADE",
    ),
)
Index("ix_links_tenant_target", links.c.tenant_id, links.c.target_url)

resources = Table(
    "resources",
    metadata,
    Column("id", UUID(as_uuid=True), nullable=False),
    Column("tenant_id", UUID(as_uuid=True), nullable=False),
    Column("page_id", UUID(as_uuid=True), nullable=False),
    Column("position", Integer, nullable=False),
    Column("url", Text, nullable=False),
    Column("resource_type", String(40), nullable=False),
    Column("content", Text),
    Column("size_bytes", Integer),
    UniqueConstraint("tenant_id", "id", name="uq_resources_tenant_id"),
    UniqueConstraint(
        "tenant_id",
        "page_id",
        "position",
        name="uq_resources_tenant_page_position",
    ),
    ForeignKeyConstraint(
        ["tenant_id", "page_id"],
        ["pages.tenant_id", "pages.id"],
        name="fk_resources_tenant_page",
        ondelete="CASCADE",
    ),
)
Index("ix_resources_tenant_type", resources.c.tenant_id, resources.c.resource_type)

findings = Table(
    "findings",
    metadata,
    Column("id", UUID(as_uuid=True), nullable=False),
    Column("tenant_id", UUID(as_uuid=True), nullable=False),
    Column("job_id", UUID(as_uuid=True), nullable=False),
    Column("page_id", UUID(as_uuid=True)),
    Column("position", Integer, nullable=False),
    Column("analyzer", String(100), nullable=False),
    Column("finding_type", String(100), nullable=False),
    Column("severity", String(30), nullable=False),
    Column("title", Text, nullable=False),
    Column("description", Text, nullable=False),
    Column("evidence", Text, nullable=False),
    Column("recommendation", Text, nullable=False),
    Column("location", Text),
    Column("created_at", DateTime(timezone=True), nullable=False),
    UniqueConstraint("tenant_id", "id", name="uq_findings_tenant_id"),
    UniqueConstraint(
        "tenant_id",
        "job_id",
        "page_id",
        "analyzer",
        "finding_type",
        "position",
        name="uq_findings_idempotency",
    ),
    ForeignKeyConstraint(
        ["tenant_id", "job_id"],
        ["crawl_jobs.tenant_id", "crawl_jobs.id"],
        name="fk_findings_tenant_job",
        ondelete="CASCADE",
    ),
    ForeignKeyConstraint(
        ["tenant_id", "page_id"],
        ["pages.tenant_id", "pages.id"],
        name="fk_findings_tenant_page",
        ondelete="CASCADE",
    ),
)
Index("ix_findings_tenant_job", findings.c.tenant_id, findings.c.job_id)
Index("ix_findings_tenant_severity", findings.c.tenant_id, findings.c.severity)
