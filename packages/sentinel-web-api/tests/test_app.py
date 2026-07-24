from uuid import uuid4

import httpx
import pytest
from httpx import ASGITransport
from sentinel_web_api.app import InMemoryControlPlane, StaticJwtDecoder, create_app

control_plane = InMemoryControlPlane()
tenant_id = uuid4()
other_tenant = uuid4()
decoder = StaticJwtDecoder(
    {
        "operator-token": {
            "sub": "operator",
            "tenant_id": str(tenant_id),
            "role": "operator",
        },
        "viewer-token": {
            "sub": "viewer",
            "tenant_id": str(tenant_id),
            "role": "viewer",
        },
        "other-token": {
            "sub": "other",
            "tenant_id": str(other_tenant),
            "role": "operator",
        },
    }
)
app = create_app(control_plane, decoder)


@pytest.fixture
def client():
    return httpx.AsyncClient(transport=ASGITransport(app=app), base_url="http://test")


def setup_function() -> None:
    control_plane.sites.clear()
    control_plane.jobs.clear()
    control_plane.idempotency.clear()
    control_plane.published.clear()


def auth(token: str = "operator-token") -> dict[str, str]:
    return {"Authorization": f"Bearer {token}"}


@pytest.mark.asyncio
async def test_health_and_readiness_are_public(client: httpx.AsyncClient) -> None:
    async with client:
        assert (await client.get("/healthz")).json()["status"] == "ok"
        assert (await client.get("/readyz")).json()["status"] == "ok"


@pytest.mark.asyncio
async def test_authenticated_tenant_site_and_idempotent_job(client: httpx.AsyncClient) -> None:
    async with client:
        site_response = await client.post(
            "/api/v1/sites",
            headers=auth(),
            json={
                "name": "Example",
                "seed_url": "https://example.com",
                "normalized_url": "https://example.com/",
            },
        )
        assert site_response.status_code == 201
        site_id = site_response.json()["id"]

        payload = {"site_id": site_id, "idempotency_key": "request-123"}
        first = await client.post("/api/v1/jobs", headers=auth(), json=payload)
        second = await client.post("/api/v1/jobs", headers=auth(), json=payload)
        assert first.status_code == 202
        assert second.status_code == 202
        assert first.json()["id"] == second.json()["id"]
        assert len(control_plane.published) == 1
        assert control_plane.published[0].stage.value == "crawl"
        assert control_plane.published[0].tenant_id == tenant_id


@pytest.mark.asyncio
async def test_token_tenant_cannot_read_another_tenants_job(client: httpx.AsyncClient) -> None:
    async with client:
        site = (
            await client.post(
                "/api/v1/sites",
                headers=auth(),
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
                headers=auth(),
                json={"site_id": site["id"], "idempotency_key": "tenant-job"},
            )
        ).json()

        response = await client.get(
            f"/api/v1/jobs/{job['id']}",
            headers=auth("other-token"),
        )

    assert response.status_code == 404


@pytest.mark.asyncio
async def test_untrusted_tenant_header_cannot_override_token(client: httpx.AsyncClient) -> None:
    headers = auth()
    headers["X-Tenant-ID"] = str(other_tenant)
    async with client:
        response = await client.post(
            "/api/v1/sites",
            headers=headers,
            json={
                "name": "Example",
                "seed_url": "https://example.com",
                "normalized_url": "https://example.com/",
            },
        )

    assert response.status_code == 201
    assert response.json()["tenant_id"] == str(tenant_id)


@pytest.mark.asyncio
async def test_missing_authentication_is_rejected(client: httpx.AsyncClient) -> None:
    async with client:
        response = await client.post(
            "/api/v1/sites",
            json={
                "name": "Example",
                "seed_url": "https://example.com",
                "normalized_url": "https://example.com/",
            },
        )

    assert response.status_code == 401


@pytest.mark.asyncio
async def test_viewer_cannot_create_site(client: httpx.AsyncClient) -> None:
    async with client:
        response = await client.post(
            "/api/v1/sites",
            headers=auth("viewer-token"),
            json={
                "name": "Example",
                "seed_url": "https://example.com",
                "normalized_url": "https://example.com/",
            },
        )

    assert response.status_code == 403


@pytest.mark.asyncio
async def test_dashboard_endpoints(client: httpx.AsyncClient) -> None:
    async with client:
        site_response = await client.post(
            "/api/v1/sites",
            headers=auth(),
            json={
                "name": "Example",
                "seed_url": "https://example.com",
                "normalized_url": "https://example.com/",
            },
        )
        site_id = site_response.json()["id"]

        job_response = await client.post(
            "/api/v1/jobs",
            headers=auth(),
            json={"site_id": site_id, "idempotency_key": "dashboard-job-123"},
        )
        job_id = job_response.json()["id"]

        # List jobs
        jobs = (await client.get("/api/v1/jobs", headers=auth())).json()
        assert len(jobs) == 1
        assert jobs[0]["id"] == job_id

        # Get site
        site = (await client.get(f"/api/v1/sites/{site_id}", headers=auth())).json()
        assert site["id"] == site_id
        assert site["name"] == "Example"

        # List pages
        pages = (await client.get(f"/api/v1/jobs/{job_id}/pages", headers=auth())).json()
        assert pages == []

        # List findings
        findings = (await client.get(f"/api/v1/jobs/{job_id}/findings", headers=auth())).json()
        assert findings == []

        # Serve dashboard
        dashboard_res = await client.get("/dashboard")
        assert dashboard_res.status_code == 200
        assert b"Sentinel Web" in dashboard_res.content
