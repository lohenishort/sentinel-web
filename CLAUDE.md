# Sentinel Web — Enterprise Project Guide

This document is the authoritative implementation guide for Sentinel Web. Read it
before changing architecture or package boundaries. Where older sections of the SRS,
SAD, or sprint plan conflict with this guide, the enterprise architecture sections in
those documents take precedence.

## Product

**Sentinel Web** is a self-hostable website intelligence and integrity platform for
passive crawling, indexing, analysis, and monitoring. It detects SEO spam,
unauthorized content changes, suspicious behavior, and structural anomalies without
executing target-site JavaScript.

- **Language:** Python 3.11+
- **Architecture:** Durable pipes-and-filters with idempotent stage boundaries
- **Enterprise profile (default):** FastAPI + PostgreSQL + Redis + distributed workers
  + S3-compatible artifact storage
- **Offline profile:** CLI + SQLite + local filesystem artifacts
- **Distribution:** Python packages, CLI, API/worker containers
- **Target users:** Security teams, SEO teams, SREs, agencies, and site owners

## Non-Negotiable Architecture

1. PostgreSQL is the production source of truth. SQLite is an offline adapter only.
2. Every persisted business record is tenant-scoped. Tenant identity comes from the
   authenticated context, never from an untrusted request body alone.
3. Pipeline task delivery is at least once. Every stage must be idempotent and use
   stable idempotency keys, guarded state transitions, and retry-safe writes.
4. Redis provides queue transport, cache, leases, rate limits, and cancellation
   signals; PostgreSQL remains authoritative for durable job state.
5. Raw HTML, generated reports, and large artifacts live in S3-compatible storage in
   enterprise mode and the local filesystem offline. Relational rows store immutable
   artifact references and checksums.
6. Analyzers are deterministic pure computation. Optional external AI/embedding calls
   occur only in separately configured enrichment/indexing services.
7. Secrets never enter task payloads, database snapshots, logs, or reports. Resolve
   them at process boundaries through the secrets package.
8. API, workers, and CLI depend on protocols/services, not concrete backends.
9. Passive-analysis safety remains mandatory: HTTP GET/HEAD only by default; never
   execute crawled JavaScript, HTML, or CSS.
10. External publishing, deployment, or release creation requires explicit user
    confirmation even when the local release candidate is complete.

## Deployment Profiles

### Enterprise (default)

```text
Client/CLI → FastAPI control plane → PostgreSQL
                  │                    ↑
                  ├→ Redis queues → Worker pools
                  │                    ├→ Crawler → Parser → Indexer
                  │                    ├→ Analyzer → Reporter
                  │                    └→ S3-compatible artifacts
                  └→ Auth/RBAC, audit, metrics, tracing
```

### Offline

```text
CLI → synchronous pipeline → SQLite + filesystem artifacts
```

Both profiles use the same domain models, normalization rules, analyzers, report
formats, and backend contract tests.

## Pipeline Stages

1. **Crawler:** HTTP fetch, robots policy, durable frontier, retries, rate limits.
2. **Parser:** lenient HTML extraction and cryptographic hashes.
3. **Indexer:** transactional metadata persistence, artifact references, search.
4. **Analyzer:** deterministic SEO/Security/Integrity/Historical/Link findings.
5. **Reporter:** XSS-safe HTML, JSON, and Markdown reports.

Distributed workers route stages to separate queues. Payload schemas are versioned;
large content is passed by artifact reference, not embedded in queue messages.

## Core Packages

| Package | Responsibility |
|---|---|
| `sentinel-web-models` | Tenant-aware domain records and task payload contracts |
| `sentinel-web-config` | Strict deployment-profile settings |
| `sentinel-web-storage` | Async repository/unit-of-work protocols |
| `sentinel-web-storage-postgres` | SQLAlchemy async repositories and Alembic migrations |
| `sentinel-web-storage-sqlite` | Offline storage adapter |
| `sentinel-web-workers` | Redis/Celery routing, leases, retries, cancellation |
| `sentinel-web-api` | Versioned FastAPI control plane |
| `sentinel-web-auth` | OIDC/JWT, API keys, RBAC, tenant context |
| `sentinel-web-audit` | Append-only hash-chained audit events |
| `sentinel-web-secrets` | Secret resolution without payload/log exposure |
| `sentinel-web-observability` | Structured logs, metrics, traces, redaction |
| `sentinel-web-embeddings` | Optional provider-neutral semantic enrichment |

## Data and Security Requirements

- Use UUID identifiers for enterprise entities and include `tenant_id` on all tenant
  data. Use composite uniqueness/indexes beginning with `tenant_id`.
- Enforce state-machine transitions and optimistic concurrency for crawl jobs.
- Hash API keys; never store recoverable plaintext keys.
- Keep audit events append-only and hash-linked per tenant.
- Bound HTTP response size, parser input size, concurrency, crawl depth, page count,
  tenant quotas, and per-domain request rate.
- Plugin subprocesses do not constitute a sandbox. Enterprise plugin isolation must
  use explicit capabilities and restricted process/container execution.

## Quality Gates

- Ruff formatting/linting and static typing
- Unit and shared backend contract tests
- PostgreSQL/Redis/MinIO integration tests
- Migration upgrade/downgrade tests
- Multi-tenant isolation, RBAC, idempotency, retry, cancellation, and audit tests
- Cross-platform offline tests; Linux container enterprise tests
- Security/dependency scans, load tests, and release smoke tests

## Source Documents

- `SRS.md` and `SRS-Comprehensive.md`: domain requirements plus enterprise addenda
- `SAD.md`: authoritative deployment/data-flow architecture
- `Agile-Sprint-Plan.md`: enterprise delivery roadmap
