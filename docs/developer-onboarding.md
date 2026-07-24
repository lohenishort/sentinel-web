# Sentinel Web — Developer Onboarding Guide

This document outlines instructions for setting up the local development environment, running tests, linting, formatting, and contributing to Sentinel Web.

## Prerequisites

- **Python**: Version 3.11 or newer.
- **Package Manager**: [uv](https://docs.astral.sh/uv/) (workspace support is mandatory).
- **Services (Enterprise profile)**: PostgreSQL, Redis, and MinIO/S3 (optional for local testing, required for integration testing).

---

## Local Setup

1. **Clone the repository** and check out the active branch:
   ```bash
   git checkout claude/cool-williams-d7a3be
   ```

2. **Synchronize dependencies** (this installs all 24 workspace packages in editable mode):
   ```bash
   uv sync
   ```

3. **Check virtual environment**:
   ```bash
   .venv/bin/python --version
   ```

---

## Testing

Each package in the `packages/` directory has its own isolated tests. Run tests from the root workspace folder.

### Run tests for a specific package:
```bash
uv run --package sentinel-web-models pytest packages/sentinel-web-models/tests/
```

### Run tests for all packages:
```bash
make test
```
*Note: Make targets run `pytest` via `uv run`. Ensure your environment has all dependent packages properly synchronized.*

---

## Code Quality: Linting & Formatting

Sentinel Web uses **Ruff** for fast linting and formatting. Ruff is run across the workspace.

### Check linting and format rules:
```bash
make lint
```
*(Equivalent to `ruff check packages/*/src/ && ruff format --check packages/*/src/`)*

### Apply automated fixes and format code:
```bash
make format
```
*(Equivalent to `ruff check --fix packages/*/src/ && ruff format packages/*/src/`)*

---

## Workspace Development Guidelines

1. **Keep dependencies acyclic**: Always check the architecture layered diagram. Lower packages (Layer 0, Layer 1) must never import from higher packages (Layer 2, Layer 3, Layer 4).
2. **Use absolute imports**: Imports from local modules must be fully qualified relative to the package's public namespace (e.g. `from sentinel_web_models.platform import Site`).
3. **Explicit public exports**: Declare public APIs in each package's `__init__.py` using the `__all__` list.
4. **Utc-aware datetime**: Always use timezone-aware datetime objects in UTC.
5. **No plain credentials**: Never write API keys, secret strings, or bearer tokens to logs or configuration database tables. Redact these values using `sentinel-web-observability`.
