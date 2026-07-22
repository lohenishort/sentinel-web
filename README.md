# Sentinel Web

**Local-First Website Intelligence & Integrity Monitoring Platform**

Self-hostable platform for crawling, indexing, analyzing, and monitoring websites. Detects SEO spam, unauthorized content modifications, suspicious behavior, and structural anomalies through passive analysis.

## Monorepo Structure

This is a **uv workspace monorepo** with 24 independent Python packages under `packages/`:

```
Layer 0: Core Data
  sentinel-web-models   — Dataclasses (Page, Finding, CrawlResult, etc.)
  sentinel-web-config   — Configuration loading, validation, Pydantic settings

Layer 1: Foundation
  sentinel-web-storage           — StorageBackend Protocol (pure interface)
  sentinel-web-crawler-http      — httpx client, robots.txt, auth handlers
  sentinel-web-parser-html       — lxml/BS4 HTML extraction, hashing
  sentinel-web-secrets           — Vault integration, Fernet encryption
  sentinel-web-observability     — structlog, Prometheus, OpenTelemetry

Layer 2: Implementation
  sentinel-web-crawler           — Crawler orchestrator, URL normalizer, scheduler
  sentinel-web-parser            — Parser orchestrator
  sentinel-web-storage-sqlite    — SQLite storage backend
  sentinel-web-storage-postgres  — PostgreSQL storage backend + S3 blob store
  sentinel-web-indexer           — Indexer, Whoosh FTS, migrations
  sentinel-web-analyzer          — Analyzer dispatcher, BaseAnalyzer ABC
  sentinel-web-plugins           — PluginBase, subprocess isolation
  sentinel-web-auth              — JWT, OAuth2, RBAC, API keys
  sentinel-web-audit             — Immutable audit log

Layer 3: Domain Logic
  sentinel-web-analyzer-seo       — 8 SEO detection rules
  sentinel-web-analyzer-security  — 6 security detection rules
  sentinel-web-analyzer-integrity — Integrity, historical, link analysis
  sentinel-web-reporter           — HTML/JSON/MD report generation
  sentinel-web-graph              — Graph engine, GraphML export

Layer 4: Application
  sentinel-web-cli      — CLI (argparse), pipeline orchestration
  sentinel-web-api      — FastAPI REST API
  sentinel-web-workers  — Celery background workers
```

## Development

```bash
# Prerequisites: Python 3.11+, uv

# Install all packages in editable mode
uv sync

# Run tests for a specific package
uv run --package sentinel-web-models pytest packages/sentinel-web-models/tests/

# Run tests for all packages
make test

# Lint
make lint

# Build a package for publishing
make build-models
```

## API

See `docs/api-reference.md` for the full OpenAPI specification.

## License

MIT
