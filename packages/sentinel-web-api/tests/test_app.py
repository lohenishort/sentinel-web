from uuid import uuid4

import httpx
import pytest
from httpx import ASGITransport
from sentinel_web_api.app import app, control_plane


@pytest.fixture
def client():
    return httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


def setup_function() -> None:
    control_plane.sites.clear()
    control_plane.jobs.clear()
    control_plane.idempotency.clear()


@pytest.mark.asyncio
async def test_health_and_readiness(client: httpx.AsyncClient) -> None:
    async with client:
        assert (await client.get("/healthz")).json()["status"] == "ok"
        assert (await client.get("/readyz")).json()["status"] == "ok"


@pytest.mark.asyncio
async def test_tenant_scoped_site_and_idempotent_job(client: httpx.AsyncClient) -> None:
    tenant_id = uuid4()
    headers = {"X-Tenant-ID": str(tenant_id)}
    async with client:
        site_response = await client.post(
            "/api/v1/sites",
            headers=headers,
            json={
                "name": "Example",
                "seed_url": "https://example.com",
                "normalized_url": "https://example.com/",
            },
        )
        assert site_response.status_code == 201
        site_id = site_response.json()["id"]

        payload = {"site_id": site_id, "idempotency_key": "request-123"}
        first = await client.post("/api/v1/jobs", headers=headers, json=payload)
        second = await client.post("/api/v1/jobs", headers=headers, json=payload)
        assert first.status_code == 202
        assert second.status_code == 202
        assert first.json()["id"] == second.json()["id"]


@pytest.mark.asyncio
async def test_tenant_cannot_read_another_tenants_job(client: httpx.AsyncClient) -> None:
    tenant_id = uuid4()
    other_tenant = uuid4()
    headers = {"X-Tenant-ID": str(tenant_id)}
    async with client:
        site = (
            await client.post(
                "/api/v1/sites",
                headers=headers,
                json={
                    "name": "Example",
                    "seed_url": "https://example.com",
                    "normalized_url": "https://example.com/",
                },
            )
        ).json()
        job = (
            await client.post(
                "/api/v1/jobs",
                headers=headers,
                json={"site_id": site["id"], "idempotency_key": "tenant-job"},
            )
        ).json()

        response = await client.get(
            f"/api/v1/jobs/{job['id']}",
            headers={"X-Tenant-ID": str(other_tenant)},
        )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_job_requires_tenant_context(client: httpx.AsyncClient) -> None:
    async with client:
        response = await client.post(
            "/api/v1/sites",
            json={
                "name": "Example",
                "seed_url": "https://example.com",
                "normalized_url": "https://example.com/",
            },
        )

    assert response.status_code == 422
