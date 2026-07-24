# Sentinel Web — Architecture Documentation

This document describes the high-level architecture, pipeline flows, package layout, and storage design for the Sentinel Web platform.

## Architecture Patterns

Sentinel Web uses a **pipes-and-filters** architectural pattern for its distributed crawler/analyzer pipeline, and a strictly layered **dependency-flow** layout for its package structure.

```text
Layer 4: Applications (CLI, FastAPI, Celery Workers)
    ↓
Layer 3: Domain Logic (Analyzers, Reporter, Graphs)
    ↓
Layer 2: Implementations & Orchestration (Crawler, Parser, Storage Backends, Auth, Audit)
    ↓
Layer 1: Foundation & I/O (Storage/Queue Protocols, HTTP Client, HTML Parsing, Secrets)
    ↓
Layer 0: Core Data (Dataclasses & Shared Configurations)
```

### Multi-Tenant Isolation
All business entities and data rows in Sentinel Web are scoped to a specific tenant using `tenant_id` UUID columns. Databases use composite indexing starting with `tenant_id` to guarantee tenant isolation at the query layer.

### Idempotency and State Transition
Pipeline state transitions for crawl jobs follow a strict state-machine flow:
`queued` ➔ `running` ➔ `cancelling` ➔ `completed` / `failed` / `cancelled`.
At-least-once task delivery is made safe using stable idempotency keys and transactional upserts in PostgreSQL.

---

## Pipeline Workflow

The crawl-to-report pipeline processes pages asynchronously:

```text
Seed URLs ➔ CRAWLER ➔ PARSER ➔ INDEXER ➔ ANALYZER ➔ REPORTER
                 ↑         │         │          │
                 │         │         ▼          │
                 └─ discovered URLs   Findings stored to database
```

1. **Crawler**: Submits an HTTP request to pages. Supports robots.txt parsing and rate limiting. Emits a `CrawlResult`.
2. **Parser**: Decodes raw HTML, sanitizes, hashes the document structures, and extracts links/resources. Emits a `ParseResult`.
3. **Indexer**: Persists Page, Links, and Resources. Performs full-text index updates, checks/updates snapshot history, and sends newly discovered URLs back into the Crawl frontier.
4. **Analyzer**: Deterministically dispatches SEO, security, and integrity rule engines over the page context to produce `Finding` records.
5. **Reporter**: Calculates aggregate risk scores and generates Markdown, JSON, and HTML reports.

---

## Storage & Queue Model

### Database Tables (PostgreSQL / SQLite)
The SQL schema models the following primary tables (with Alembic migrations):
- `websites`: Root registered target websites.
- `sessions`: Active crawl sessions.
- `pages`: Extracted page text and metadata.
- `links`: Outbound links discovered on pages.
- `resources`: Sub-resources (scripts, images, stylesheets).
- `snapshots`: Crytographic hashes tracking page structure changes over time.
- `findings`: Security vulnerabilities, SEO warnings, or integrity findings.
- `reports`: Cached or published audit summaries.
- `audit_events`: Tamper-evident, hash-linked log of user/API operations.

### Blob / Artifact Storage
Large assets (raw HTML crawled pages, large report exports) are stored in object storage:
- **Enterprise Profile**: AWS S3 or MinIO S3-compatible bucket.
- **Offline Profile**: Local filesystem path.

Immutable content-addressed references (SHA-256 keys) are stored in the database tables.

### Messaging and Leases
Distributed worker queues are powered by Redis Streams. Leases on crawl jobs are maintained atomically using Redis-based locks to ensure no task is executed concurrently by separate worker nodes.
