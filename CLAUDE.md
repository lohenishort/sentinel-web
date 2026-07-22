# Sentinel Web — Project Guide

This file is the repository-level guide for Claude Code sessions working on Sentinel Web.
Read it before making changes, and keep it synchronized with the repository's actual state.

## Project Overview

**Sentinel Web** is a self-hostable website intelligence and integrity-monitoring platform.
It crawls, indexes, analyzes, and monitors websites to detect SEO spam, unauthorized
content changes, suspicious behavior, broken links, and structural anomalies through
passive analysis.

The original single-process, SQLite-first CLI design is being expanded into an
enterprise-capable, multi-tenant, API-first platform while preserving local and
self-hosted deployment options.

- **Language:** Python 3.11+
- **Repository:** Git monorepo on branch `main`
- **Package manager:** `uv` workspace
- **Architecture:** Pipes-and-Filters pipeline with strictly layered packages
- **Storage targets:** SQLite for local use; PostgreSQL and S3-compatible blobs for server deployments
- **Search:** Whoosh full-text search in the local implementation
- **Entry points:** CLI, FastAPI service, and Celery workers
- **Distribution:** 24 independently versioned `sentinel-web-*` Python packages
- **Target audience:** Security engineers, SEO specialists, SREs, and site owners

## Authoritative Source Documents

These files are already written and should be treated as read-only unless the user
explicitly asks to change them:

| File | Content |
|------|---------|
| `SRS.md` | Draft SRS v0.1 — functional and non-functional requirements |
| `SRS-Comprehensive.md` | Final SRS v1.0 — personas and Given/When/Then acceptance criteria |
| `SAD.md` | System Architecture v1.0 — component design, schemas, and data flow |
| `Agile-Sprint-Plan.md` | 12-sprint delivery plan — 109 stories and 428 story points |
| `README.md` | Current repository and development overview |

The detailed monorepo architecture plan is stored outside the repository at:

`C:\Users\lohen\.claude\plans\based-on-document-avaible-ticklish-thompson.md`

A repository `docs/` tree is planned but has not yet been created.

## Current Repository State

The initial monorepo scaffold is committed on `main`:

- **Commit:** `05d25cc`
- **Message:** `feat: initial monorepo scaffold — Sentinel Web`
- **Workspace:** all 24 package manifests are registered in the root `pyproject.toml`
- **Implemented package:** `sentinel-web-models` contains the initial shared dataclasses and errors
- **Pending Layer 0 work:** `sentinel-web-config` has a package manifest but no implementation yet
- **Layers 1–4:** package manifests and partial namespace scaffolds exist; functional implementations remain pending
- **Tests:** package test suites still need to be implemented and expanded
- **Not yet added:** Dockerfiles, Docker Compose stack, changed-package scripts, publishing workflow, and repository `docs/`

Do not describe a scaffold package as implemented merely because its `pyproject.toml` or
`__init__.py` exists. Verify files and tests before updating this status.

## Monorepo Layout

```text
packages/
├── sentinel-web-models             # Layer 0 — shared dataclasses and exceptions
├── sentinel-web-config             # Layer 0 — typed configuration and loading
├── sentinel-web-storage            # Layer 1 — StorageBackend protocol
├── sentinel-web-crawler-http       # Layer 1 — HTTP transport, robots, auth, retries
├── sentinel-web-parser-html        # Layer 1 — HTML extraction and hashing
├── sentinel-web-secrets            # Layer 1 — Vault, environment, encryption
├── sentinel-web-observability      # Layer 1 — logs, metrics, tracing, health
├── sentinel-web-crawler            # Layer 2 — crawl orchestration and URL scheduling
├── sentinel-web-parser             # Layer 2 — parser orchestration
├── sentinel-web-storage-sqlite     # Layer 2 — local SQLite backend
├── sentinel-web-storage-postgres   # Layer 2 — PostgreSQL and S3 backend
├── sentinel-web-indexer            # Layer 2 — persistence, snapshots, and FTS
├── sentinel-web-analyzer           # Layer 2 — analyzer contracts and dispatcher
├── sentinel-web-plugins            # Layer 2 — plugin discovery and isolation
├── sentinel-web-auth               # Layer 2 — JWT, OAuth2, RBAC, and API keys
├── sentinel-web-audit              # Layer 2 — immutable audit records
├── sentinel-web-analyzer-seo       # Layer 3 — SEO rules
├── sentinel-web-analyzer-security  # Layer 3 — security rules
├── sentinel-web-analyzer-integrity # Layer 3 — integrity, history, and link rules
├── sentinel-web-reporter           # Layer 3 — HTML, JSON, and Markdown reports
├── sentinel-web-graph              # Layer 3 — graph construction and GraphML
├── sentinel-web-cli                # Layer 4 — local CLI application
├── sentinel-web-api                # Layer 4 — FastAPI service
└── sentinel-web-workers            # Layer 4 — Celery workers
```

The root `pyproject.toml` is a virtual workspace manifest, not an installable package.
Each package owns its own `pyproject.toml`, version, source tree, and test suite.

## Dependency Rules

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

Rules:

1. Never introduce a dependency from a lower layer to a higher layer.
2. Shared transport-neutral dataclasses and exceptions belong in `sentinel-web-models`.
3. Configuration types and loading behavior belong in `sentinel-web-config`.
4. Pure interfaces belong in foundation packages; concrete backends belong in implementation packages.
5. Application packages must remain thin and delegate behavior to library packages.
6. Internal workspace dependencies use published package names plus `[tool.uv.sources]` workspace mappings.
7. Avoid moving domain-specific behavior into `models`, `config`, CLI, API routes, or worker task wrappers.

## Pipeline

```text
Seed URLs → CRAWLER → PARSER → INDEXER → ANALYZER → REPORTER → Files/API
                 ↑         |         |          |
                 |         |         v          |
                 +---- discovered URLs ---- Findings persisted by storage
```

Per-page flow:

1. Crawler performs an asynchronous HTTP request and emits a `CrawlResult`.
2. Parser extracts a `Page`, links, and resources into a `ParseResult`.
3. Indexer persists data, updates full-text search, creates snapshots, and returns newly discovered URLs.
4. Analyzer dispatches SEO, security, integrity, historical, and link analyzers to produce findings.
5. Reporter renders stored results as HTML, JSON, or Markdown.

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

As typed configuration is implemented, prefer the appropriate configuration model over
an unstructured `dict` without violating published package boundaries.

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

See `SAD.md` §3.2 for the full schema. Keep the storage protocol backend-neutral so both
SQLite and PostgreSQL implementations satisfy the same behavioral contract.

## Development Commands

Run commands from the repository root.

```bash
uv sync
```

```bash
uv run pytest
```

```bash
uv run --package sentinel-web-models pytest packages/sentinel-web-models/tests/
```

```bash
ruff check packages/*/src/
```

```bash
ruff format --check packages/*/src/
```

```bash
uv build --package sentinel-web-models
```

Equivalent `Makefile` targets include `make install`, `make test`, `make lint`,
`make format`, `make test-<name>`, and `make build-<name>`.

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

The shared coverage target is 80% branch-aware coverage. CI currently lints all source
packages and runs a test matrix across all 24 packages on pushes and pull requests to
`main`.

## Implementation Order

Follow dependency order unless the user requests a different scope:

1. **Layer 0:** finish `sentinel-web-config`; stabilize `sentinel-web-models` and tests.
2. **Layer 1:** storage protocol, HTTP transport, HTML extraction, secrets, observability.
3. **Layer 2:** crawler/parser orchestration, storage backends, indexer, analyzer core, plugins, auth, audit.
4. **Layer 3:** SEO/security/integrity analyzers, reporter, graph engine.
5. **Layer 4:** CLI, API, workers.
6. **Delivery:** containers, changed-package CI scripts, publishing, deployment and package docs.

## Team Ownership Reference

- **Dev 1 (Senior Backend):** crawler, indexer, storage, CLI
- **Dev 2 (Backend):** parser, graph engine, link analyzer
- **Dev 3 (Security/QA):** analyzers, plugin system, testing
- **Dev 4 (Full-Stack):** reporter, CLI, documentation, DevOps
- **Lead (Tech Lead):** architecture, integration, code review, configuration
