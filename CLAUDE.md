# Sentinel Web — Project Guide

This file is the repository-level guide for Claude Code sessions working on Sentinel Web. Read it before making changes, and keep it synchronized with the repository's actual state.

## Project Overview

**Sentinel Web** is a self-hostable website intelligence and integrity platform for passive crawling, indexing, analysis, and monitoring. It detects SEO spam, unauthorized content changes, suspicious behavior, and structural anomalies without executing target-site JavaScript.

- **Language:** Python 3.11+
- **Repository:** Git monorepo on branch `main`
- **Package manager:** `uv` workspace
- **Architecture:** Durable pipes-and-filters pipeline with strictly layered packages and idempotent stage boundaries
- **Enterprise profile (default):** FastAPI + PostgreSQL + Redis + distributed workers + S3-compatible artifact storage
- **Offline profile:** CLI + SQLite + local filesystem artifacts
- **Distribution:** Python packages, CLI, API/worker containers
- **Target users:** Security teams, SEO teams, SREs, agencies, and site owners

## Non-Negotiable Architecture

1. PostgreSQL is the production source of truth. SQLite is an offline adapter only.
2. Every persisted business record is tenant-scoped. Tenant identity comes from the authenticated context, never from an untrusted request body alone.
3. Pipeline task delivery is at least once. Every stage must be idempotent and use stable idempotency keys, guarded state transitions, and retry-safe writes.
4. Redis provides queue transport, cache, leases, rate limits, and cancellation signals; PostgreSQL remains authoritative for durable job state.
5. Raw HTML, generated reports, and large artifacts live in S3-compatible storage in enterprise mode and the local filesystem offline. Relational rows store immutable artifact references and checksums.
6. Analyzers are deterministic pure computation. Optional external AI/embedding calls occur only in separately configured enrichment/indexing services.
7. Secrets never enter task payloads, database snapshots, logs, or reports. Resolve them at process boundaries through the secrets package.
8. API, workers, and CLI depend on protocols/services, not concrete backends.
9. Passive-analysis safety remains mandatory: HTTP GET/HEAD only by default; never execute crawled JavaScript, HTML, or CSS.
10. External publishing, deployment, or release creation requires explicit user confirmation even when the local release candidate is complete.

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

Both profiles use the same domain models, normalization rules, analyzers, report formats, and backend contract tests.

## Authoritative Source Documents

These files are already written and should be treated as read-only unless the user explicitly asks to change them:

| File | Content |
|------|---------|
| `SRS.md` | Draft SRS v0.1 — functional and non-functional requirements |
| `SRS-Comprehensive.md` | Final SRS v1.0 — personas and Given/When/Then acceptance criteria |
| `SAD.md` | System Architecture v1.0 — component design, schemas, and data flow |
| `Agile-Sprint-Plan.md` | 12-sprint delivery plan — 109 stories and 428 story points |
| `README.md` | Current repository and development overview |

## Current Repository State

The monorepo contains 24 packages registered in the root `pyproject.toml`.

### Implementation Status:
- **Layer 0 (Core Data)**:
  - `sentinel-web-models`: Fully implemented (shared dataclasses and exceptions).
  - `sentinel-web-config`: Fully implemented (typed config loading and validation).
  - `sentinel-web-embeddings`: Fully implemented (validated embedding configuration & vector similarity).
- **Layer 1 (Foundation)**:
  - `sentinel-web-storage`: Fully implemented (StorageBackend and queue protocols/contracts).
  - `sentinel-web-crawler-http`: Fully implemented (HTTP client, robots.txt compliance, rate limits).
  - `sentinel-web-parser-html`: Fully implemented (lxml/BS4 HTML parser, page/DOM hashing).
  - `sentinel-web-secrets`: **Scaffolded skeleton only** (`__init__.py` stub).
  - `sentinel-web-observability`: Fully implemented (structured log redaction, trace context propagation).
- **Layer 2 (Implementation & Orchestration)**:
  - `sentinel-web-crawler`: Fully implemented (durable frontier, scheduler, normalizer).
  - `sentinel-web-parser`: Fully implemented (parser orchestrator).
  - `sentinel-web-storage-sqlite`: **Scaffolded skeleton only** (`__init__.py` stub).
  - `sentinel-web-storage-postgres`: Fully implemented (SQLAlchemy repositories & Alembic migrations).
  - `sentinel-web-storage-blob`: Fully implemented (filesystem/MinIO S3 blob storage).
  - `sentinel-web-indexer`: Fully implemented (indexing parsed data into database).
  - `sentinel-web-analyzer`: Fully implemented (analyzer dispatcher).
  - `sentinel-web-plugins`: **Scaffolded skeleton only** (`__init__.py` stub).
  - `sentinel-web-auth`: Fully implemented (OIDC/JWT validator, RBAC, API keys).
  - `sentinel-web-audit`: Fully implemented (append-only hash-chained audit logging).
- **Layer 3 (Domain Logic)**:
  - `sentinel-web-analyzer-seo`: Fully implemented (SEO rule checks).
  - `sentinel-web-analyzer-security`: Fully implemented (security headers, mixed content).
  - `sentinel-web-analyzer-integrity`: Fully implemented (spam terms, client redirects).
  - `sentinel-web-reporter`: Fully implemented (HTML, JSON, Markdown reports).
  - `sentinel-web-graph`: **Scaffolded skeleton only** (`__init__.py` stub).
- **Layer 4 (Application)**:
  - `sentinel-web-cli`: **Scaffolded skeleton only** (`__init__.py` stub).
  - `sentinel-web-api`: Fully implemented (FastAPI control plane routes).
  - `sentinel-web-workers`: Fully implemented (Redis Streams daemon execution).

## Monorepo Layout & Dependency Rules

Dependencies must remain acyclic and flow downward only:

```text
Layer 4: Applications
    ↓
Layer 3: Domain logic
    ↓
Layer 2: Implementations and orchestration
    ↓
Layer 1: Foundation contracts and I/O
    ↓
Layer 0: Models and configuration
```

1. Never introduce a dependency from a lower layer to a higher layer.
2. Shared transport-neutral dataclasses and exceptions belong in `sentinel-web-models`.
3. Configuration types and loading behavior belong in `sentinel-web-config`.
4. Pure interfaces/protocols belong in foundation/contract packages; concrete backends belong in implementation packages.
5. Application packages must remain thin and delegate behavior to library packages.
6. Internal workspace dependencies use published package names plus `[tool.uv.sources]` workspace mappings.
7. Avoid moving domain-specific behavior into `models`, `config`, CLI, API routes, or worker task wrappers.

## Pipeline Stages

1. **Crawler:** HTTP fetch, robots policy, durable frontier, retries, rate limits.
2. **Parser:** lenient HTML extraction and cryptographic hashes.
3. **Indexer:** transactional metadata persistence, artifact references, search.
4. **Analyzer:** deterministic SEO/Security/Integrity/Historical/Link findings.
5. **Reporter:** XSS-safe HTML, JSON, and Markdown reports.

Distributed workers route stages to separate queues. Payload schemas are versioned; large content is passed by artifact reference, not embedded in queue messages.

## Key Interface Contracts

The SAD remains authoritative for the complete contracts. The core shape is:

```python
class Crawler:
    def __init__(self, config: dict): ...
    async def crawl(self, seed_urls: list[str]) -> AsyncIterator[CrawlResult]: ...

class Parser:
    def __init__(self, config: dict): ...
    def parse(self, crawl_result: CrawlResult) -> ParseResult: ...

class Indexer:
    def __init__(self, config: dict, backend: StorageBackend): ...
    def index(self, parse_result: ParseResult, session_id: int) -> list[str]: ...

class Analyzer:
    def __init__(self, config: dict): ...
    def analyze(self, page: Page, session_context: SessionContext) -> list[Finding]: ...

class Reporter:
    def __init__(self, config: dict): ...
    def generate(self, session_id: int) -> dict[str, str]: ...
```

As typed configuration is implemented, prefer the appropriate configuration model over an unstructured `dict` without violating published package boundaries.

## Storage Model

The architecture defines these primary tables:
- `websites`
- `sessions`
- `pages`
- `links`
- `resources`
- `snapshots`
- `findings`
- `reports`
- `schema_version` for migrations

See `SAD.md` §3.2 for the full schema. Keep the storage protocol backend-neutral so both SQLite and PostgreSQL implementations satisfy the same behavioral contract.

## Development Commands

Run commands from the repository root.

```bash
# Sync dependencies
uv sync

# Run tests for a specific package (e.g. models)
uv run --package sentinel-web-models pytest packages/sentinel-web-models/tests/

# Lint and format checks
ruff check packages/*/src/
ruff format --check packages/*/src/

# Format code
ruff check --fix packages/*/src/
ruff format packages/*/src/

# Build a package
uv build --package sentinel-web-models
```

Equivalent `Makefile` targets:
- `make install` -> `uv sync`
- `make test` -> Runs all pytest tests
- `make test-<pkg>` (e.g. `make test-models`) -> Runs tests for a specific package
- `make lint` -> Runs ruff checks and format checks
- `make format` -> Runs ruff fix and formatter
- `make build-<pkg>` -> Builds the package

## Engineering Conventions

- Support Python 3.11 and newer.
- Match surrounding naming, type annotations, docstring style, and comment density.
- Use `src/` layouts and absolute imports from each package's public namespace.
- Keep public exports explicit in package `__init__.py` files.
- Add or update tests in the package changed by the implementation.
- Prefer stdlib functionality where the architecture assigns a package no external dependency.
- Keep network tests deterministic; mock external services unless explicitly writing an integration test.
- Do not perform live crawling in unit tests.
- Use UTC-aware timestamps.
- Do not log credentials, tokens, authorization headers, cookies, or unredacted configuration secrets.
- Preserve passive-analysis scope: do not add exploit execution, destructive testing, or active attacks.
- Keep package versions independent. Use `>=0.1.0` workspace dependency ranges during pre-1.0 development.

## Quality Gates

Before calling an implementation complete:
1. Run its focused package tests.
2. Run Ruff checks and formatting checks on changed source and tests.
3. Build the changed package with `uv build --package <package>`.
4. Run tests for directly affected dependents when changing a shared contract.
5. Confirm the dependency graph remains acyclic.
6. Report skipped checks and failures truthfully.

The shared coverage target is 80% branch-aware coverage. CI currently lints all source packages and runs a test matrix across all 24 packages on pushes and pull requests to `main`.

## Team Ownership Reference

- **Dev 1 (Senior Backend):** crawler, indexer, storage, CLI
- **Dev 2 (Backend):** parser, graph engine, link analyzer
- **Dev 3 (Security/QA):** analyzers, plugin system, testing
- **Dev 4 (Full-Stack):** reporter, CLI, documentation, DevOps
- **Lead (Tech Lead):** architecture, integration, code review, configuration
