# Sentinel Web

**Enterprise website intelligence, integrity monitoring, and passive security analysis**

Sentinel Web crawls websites without executing target-site JavaScript, indexes pages,
detects SEO/security/integrity anomalies, and produces evidence-based reports. It is
self-hostable and supports two deployment profiles through the same domain contracts.

## Deployment profiles

### Enterprise (production default)

- FastAPI control plane
- PostgreSQL source of truth with tenant isolation
- Redis queues, leases, cache, rate limits, and cancellation
- Distributed crawler/parser/analyzer/reporter workers
- S3-compatible storage for raw HTML, reports, and large artifacts
- OIDC/JWT/API-key authentication, RBAC, append-only audit events
- OpenTelemetry traces, Prometheus metrics, structured redacted logs

### Offline/local

- `sentinel` CLI and synchronous pipeline
- SQLite storage adapter
- Local filesystem artifact adapter
- No network service dependencies except the target sites being audited

The offline profile is not a separate product: it uses the same models, analyzers,
report formats, and storage/blob protocols as enterprise mode.

## Monorepo structure

This is a **uv workspace monorepo**. Packages are layered by domain and deployment:

```text
Layer 0 — Domain
  sentinel-web-models       Tenant-aware records and versioned task contracts
  sentinel-web-config       Strict profile-aware Pydantic settings
  sentinel-web-embeddings   Optional 9Router/provider-neutral semantic enrichment

Layer 1 — Protocols and adapters
  sentinel-web-storage          Async repository/unit-of-work protocols
  sentinel-web-storage-postgres PostgreSQL + Alembic production backend
  sentinel-web-storage-sqlite   SQLite offline backend
  sentinel-web-secrets          Vault/KMS/environment secret resolution
  sentinel-web-observability    Logs, metrics, tracing, redaction
  sentinel-web-crawler-http     Async HTTP, robots, auth, retry adapters
  sentinel-web-parser-html      Lenient HTML extraction and hashing

Layer 2 — Pipeline and platform
  sentinel-web-crawler       Durable frontier and crawl orchestration
  sentinel-web-parser       Parser orchestration
  sentinel-web-indexer      Persistence/search/artifact indexing
  sentinel-web-analyzer     Deterministic dispatcher
  sentinel-web-workers      Redis/Celery distributed queues and leases
  sentinel-web-plugins      Explicit-capability plugin execution
  sentinel-web-auth         OIDC/JWT, API keys, RBAC, tenant context
  sentinel-web-audit        Append-only hash-chained audit log

Layer 3 — Domain logic
  sentinel-web-analyzer-seo
  sentinel-web-analyzer-security
  sentinel-web-analyzer-integrity
  sentinel-web-reporter
  sentinel-web-graph

Layer 4 — Applications
  sentinel-web-api          Versioned FastAPI control plane
  sentinel-web-cli          Local and remote CLI
```

## Development

Prerequisites: Python 3.11+ and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run pytest
uv run ruff check packages/*/src packages/*/tests
uv run ruff format --check packages/*/src packages/*/tests
```

For enterprise integration tests, start PostgreSQL, Redis, and MinIO with the
repository's Compose profile, apply migrations, then launch the API and worker
processes. Offline tests must run without those services.

## Security model

Sentinel Web performs passive analysis only. It does not execute downloaded scripts,
HTML, or CSS and does not mutate target websites. Enterprise requests and artifacts
are tenant-scoped. Credentials, cookies, bearer tokens, and provider keys are never
written to logs, task payloads, reports, or configuration snapshots.

## Documentation

- [`CLAUDE.md`](CLAUDE.md) — authoritative engineering guide
- [Setup Guide](docs/setup-guide.md) — local setup and profile deployment instructions
- [`SAD.md`](SAD.md) — enterprise architecture and data flow
- [`SRS.md`](SRS.md) — requirements and security constraints
- [`SRS-Comprehensive.md`](SRS-Comprehensive.md) — persona acceptance criteria
- [`Agile-Sprint-Plan.md`](Agile-Sprint-Plan.md) — enterprise implementation roadmap

## License

MIT
