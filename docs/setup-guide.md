# Sentinel Web Setup Guide

This guide details steps to configure and run Sentinel Web in both **Offline** and **Enterprise** profiles.

---

## Prerequisites

- **Python**: 3.11 or newer
- **Package Manager**: [uv](https://docs.astral.sh/uv/) (workspace support mandatory)
- **Docker**: For running Postgres, Redis, and MinIO in Enterprise mode

---

## Workspace Setup

Sync dependencies across all 24 workspace packages:

```bash
uv sync
```

This sets up a local virtual environment (`.venv`) and installs the project packages in editable mode.

---

## Profile 1: Offline Setup (CLI + SQLite)

The Offline profile executes pipeline stages synchronously in a single process. It uses SQLite for durable storage and the local filesystem for blobs.

### Configuration
By default, the offline profile uses `.sentinel/sentinel.db` as the database and `.sentinel/blobs/` for artifact storage.

1. **Verify offline config settings** in `packages/sentinel-web-config/src/sentinel_web_config/settings.py` or customize using a local environment file.
2. **Execute a crawl job** directly using the CLI:
   ```bash
   uv run -m sentinel_web_cli crawl --url https://example.com/
   ```

---

## Profile 2: Enterprise Setup (PostgreSQL + Redis + S3 + Workers)

The Enterprise profile supports distributed, asynchronous processing. Tasks are enqueued via Redis Streams and executed by horizontally scaled worker daemons.

### Option A: Run Entire Stack via Docker Compose
Docker Compose builds and runs all components (PostgreSQL, Redis, MinIO, API, and worker):

```bash
docker compose -f docker-compose.enterprise.yml up --build
```

### Option B: Hybrid Setup (Docker Services + Local Python Execution)
For active development, run the Postgres, Redis, and MinIO containers in the background and execute API and workers in your local virtual environment.

#### 1. Start Backing Containers
```bash
docker compose -f docker-compose.enterprise.yml up -d postgres redis minio
```

#### 2. Configure Environment Variables
Set the following environment variables or add them to a `.env` file:
```ini
SENTINEL_PROFILE=enterprise
SENTINEL_DATABASE_URL=postgresql+asyncpg://sentinel:sentinel-dev-only@localhost:5432/sentinel_web
SENTINEL_REDIS_URL=redis://localhost:6379/0
SENTINEL_BLOB_BACKEND=s3
S3_ENDPOINT=http://localhost:9000
S3_BUCKET=sentinel-web-artifacts
S3_ACCESS_KEY=sentinel-dev
S3_SECRET_KEY=sentinel-dev-secret
```

#### 3. Run FastAPI API Control Plane
```bash
uv run uvicorn sentinel_web_api.app:app --port 8000 --reload
```

#### 4. Run Distributed Workers
```bash
uv run -m sentinel_web_workers
```

---

## Verification & Usage

### 1. Web Dashboard
With the API running, navigate to the dashboard in your web browser:
```text
http://localhost:8000/dashboard
```
Enter a valid OIDC/JWT bearer token or configure local auth to inspect active jobs and findings.

### 2. API Health Checks
Confirm services are running:
```bash
curl http://localhost:8000/healthz
curl http://localhost:8000/readyz
```
