"""Versioned FastAPI control-plane application."""

from __future__ import annotations

from uuid import UUID

from fastapi import FastAPI, Header, HTTPException, status
from pydantic import BaseModel, Field
from sentinel_web_models import CrawlJob, Site


class HealthResponse(BaseModel):
    """Liveness/readiness response."""

    status: str
    version: str = "0.1.0"


class CreateSiteRequest(BaseModel):
    """Tenant-scoped website registration request."""

    name: str = Field(min_length=1, max_length=200)
    seed_url: str = Field(min_length=1, max_length=2048)
    normalized_url: str = Field(min_length=1, max_length=2048)


class CreateJobRequest(BaseModel):
    """Tenant-scoped crawl job request."""

    site_id: UUID
    idempotency_key: str = Field(min_length=8, max_length=200)
    config: dict = Field(default_factory=dict)


class InMemoryControlPlane:
    """Development service seam until repository injection is configured."""

    def __init__(self) -> None:
        """Initialize the development-only in-memory service state."""
        self.sites: dict[tuple[UUID, UUID], Site] = {}
        self.jobs: dict[tuple[UUID, UUID], CrawlJob] = {}
        self.idempotency: dict[tuple[UUID, str], CrawlJob] = {}

    async def create_site(self, tenant_id: UUID, request: CreateSiteRequest) -> Site:
        """Register a site inside a tenant namespace."""
        site = Site(
            tenant_id=tenant_id,
            name=request.name,
            seed_url=request.seed_url,
            normalized_url=request.normalized_url,
        )
        self.sites[(tenant_id, site.id)] = site
        return site

    async def create_job(self, tenant_id: UUID, request: CreateJobRequest) -> CrawlJob:
        """Create an idempotent tenant-scoped job."""
        key = (tenant_id, request.idempotency_key)
        if existing := self.idempotency.get(key):
            return existing
        site = self.sites.get((tenant_id, request.site_id))
        if site is None:
            raise HTTPException(status_code=404, detail="Site not found")
        job = CrawlJob(
            tenant_id=tenant_id,
            site_id=site.id,
            idempotency_key=request.idempotency_key,
            config=request.config,
        )
        self.jobs[(tenant_id, job.id)] = job
        self.idempotency[key] = job
        return job

    async def get_job(self, tenant_id: UUID, job_id: UUID) -> CrawlJob:
        """Read a job only inside the tenant namespace."""
        job = self.jobs.get((tenant_id, job_id))
        if job is None:
            raise HTTPException(status_code=404, detail="Job not found")
        return job


app = FastAPI(
    title="Sentinel Web API",
    version="0.1.0",
    docs_url="/docs",
    redoc_url="/redoc",
)
control_plane = InMemoryControlPlane()


@app.get("/healthz", response_model=HealthResponse, tags=["operations"])
async def healthz() -> HealthResponse:
    """Liveness endpoint that does not require database dependencies."""
    return HealthResponse(status="ok")


@app.get("/readyz", response_model=HealthResponse, tags=["operations"])
async def readyz() -> HealthResponse:
    """Readiness endpoint reserved for injected dependency health checks."""
    return HealthResponse(status="ok")


@app.post("/api/v1/sites", response_model=Site, status_code=status.HTTP_201_CREATED)
async def create_site(
    request: CreateSiteRequest,
    tenant_id: UUID = Header(alias="X-Tenant-ID"),
) -> Site:
    """Register a tenant-scoped crawl target."""
    return await control_plane.create_site(tenant_id, request)


@app.post("/api/v1/jobs", response_model=CrawlJob, status_code=status.HTTP_202_ACCEPTED)
async def create_job(
    request: CreateJobRequest,
    tenant_id: UUID = Header(alias="X-Tenant-ID"),
) -> CrawlJob:
    """Create an idempotent tenant-scoped crawl job."""
    return await control_plane.create_job(tenant_id, request)


@app.get("/api/v1/jobs/{job_id}", response_model=CrawlJob)
async def get_job(
    job_id: UUID,
    tenant_id: UUID = Header(alias="X-Tenant-ID"),
) -> CrawlJob:
    """Read a job only inside the authenticated tenant context."""
    return await control_plane.get_job(tenant_id, job_id)
