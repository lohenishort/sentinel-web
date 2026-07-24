# Sentinel Web — API Reference

This document describes the API endpoints and authentication flow for the FastAPI control plane of Sentinel Web.

## Authentication

The control plane uses Bearer Authentication (JWT) or API keys to authenticate and authorize requests.
The authentication details are resolved at runtime through OIDC.

### JWT Bearer Auth
A valid `Authorization` header must be sent with all protected endpoints:
```http
Authorization: Bearer <JWT_TOKEN>
```
The token is decoded and verified against the OIDC provider's JWKS endpoint. The token must contain:
- `tenant_id` (UUID): Tenant scope for multi-tenant isolation.
- `permissions` (List of strings): Permissions assigned to the user.

### Permissions List
- `sites:write`: Required to register new websites.
- `jobs:create`: Required to create new crawl jobs.
- `jobs:read`: Required to view crawl job details.

---

## Endpoint Reference

### Health Operations

#### Liveness Probe (`GET /healthz`)
Check if the control plane is alive. Does not check external dependencies.
* **Auth Required:** No
* **Response Status:** `200 OK`
* **Response Body:**
  ```json
  {
    "status": "ok",
    "version": "0.1.0"
  }
  ```

#### Readiness Probe (`GET /readyz`)
Check if the control plane and its databases are ready to accept requests.
* **Auth Required:** No
* **Response Status:** `200 OK` (Healthy) or `503 Service Unavailable` (Unhealthy)
* **Response Body:**
  ```json
  {
    "status": "ok",
    "version": "0.1.0"
  }
  ```

---

### Websites Management

#### Register Website (`POST /api/v1/sites`)
Register a new website under the authenticated tenant.
* **Auth Required:** Yes (Requires `sites:write` permission)
* **Request Body:**
  ```json
  {
    "name": "string (1-200 chars)",
    "seed_url": "string (1-2048 chars)",
    "normalized_url": "string (1-2048 chars)"
  }
  ```
* **Response Status:** `201 Created`
* **Response Body:**
  ```json
  {
    "id": "UUID",
    "tenant_id": "UUID",
    "name": "string",
    "seed_url": "string",
    "normalized_url": "string",
    "created_at": "ISO-8601 UTC timestamp",
    "updated_at": "ISO-8601 UTC timestamp"
  }
  ```

---

### Jobs Management

#### Create Crawl Job (`POST /api/v1/jobs`)
Idempotently create a crawl job for a site and publish the initial crawl task.
* **Auth Required:** Yes (Requires `jobs:create` permission)
* **Request Body:**
  ```json
  {
    "site_id": "UUID",
    "idempotency_key": "string (8-200 chars)",
    "config": {}
  }
  ```
* **Response Status:** `202 Accepted`
* **Response Body:**
  ```json
  {
    "id": "UUID",
    "tenant_id": "UUID",
    "site_id": "UUID",
    "status": "queued",
    "idempotency_key": "string",
    "config": {},
    "created_at": "ISO-8601 UTC timestamp",
    "updated_at": "ISO-8601 UTC timestamp"
  }
  ```

#### Get Crawl Job (`GET /api/v1/jobs/{job_id}`)
Retrieve details and status of a crawl job.
* **Auth Required:** Yes (Requires `jobs:read` permission)
* **Path Parameters:**
  - `job_id` (UUID)
* **Response Status:** `200 OK`
* **Response Body:**
  ```json
  {
    "id": "UUID",
    "tenant_id": "UUID",
    "site_id": "UUID",
    "status": "running",
    "idempotency_key": "string",
    "config": {},
    "created_at": "ISO-8601 UTC timestamp",
    "updated_at": "ISO-8601 UTC timestamp"
  }
  ```
* **Errors:**
  - `404 Not Found`: Job does not exist or belongs to another tenant.
