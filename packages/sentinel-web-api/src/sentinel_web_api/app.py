# ruff: noqa: E501
"""Versioned FastAPI control-plane application."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Any, Protocol
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, status
from fastapi.responses import HTMLResponse
from fastapi.security import HTTPAuthorizationCredentials, HTTPBearer
from pydantic import BaseModel, Field
from sentinel_web_auth import (
    AuthenticatedPrincipal,
    AuthenticationError,
    AuthorizationError,
    JwtDecoder,
    OidcJwtDecoder,
    Permission,
    principal_from_claims,
)
from sentinel_web_config import load_settings
from sentinel_web_models import CrawlJob, Finding, Page, Site, TaskEnvelope, TaskStage
from sentinel_web_storage import StorageBackend, TaskQueue
from sentinel_web_storage_postgres import PostgresRepository
from sentinel_web_workers import RedisTaskQueue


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


class ControlPlane(Protocol):
    """Service boundary used by FastAPI routes."""

    async def healthcheck(self) -> None:
        """Verify control-plane dependencies."""
        ...

    async def create_site(self, tenant_id: UUID, request: CreateSiteRequest) -> Site:
        """Register a tenant-owned site."""
        ...

    async def create_job(self, tenant_id: UUID, request: CreateJobRequest) -> CrawlJob:
        """Create an idempotent tenant crawl job."""
        ...

    async def get_job(self, tenant_id: UUID, job_id: UUID) -> CrawlJob:
        """Read a tenant crawl job."""
        ...

    async def list_jobs(self, tenant_id: UUID) -> list[CrawlJob]:
        """List all jobs for a tenant."""
        ...

    async def list_pages(self, tenant_id: UUID, job_id: UUID) -> list[Page]:
        """List all pages crawled for a job."""
        ...

    async def list_findings(self, tenant_id: UUID, job_id: UUID) -> list[Finding]:
        """List all findings recorded for a job."""
        ...

    async def get_site(self, tenant_id: UUID, site_id: UUID) -> Site | None:
        """Get site details."""
        ...

    async def close(self) -> None:
        """Release service dependencies."""
        ...


class InMemoryControlPlane:
    """Test-only service seam; never used by the production app factory."""

    def __init__(self) -> None:
        """Initialize isolated in-memory service state."""
        self.sites: dict[tuple[UUID, UUID], Site] = {}
        self.jobs: dict[tuple[UUID, UUID], CrawlJob] = {}
        self.idempotency: dict[tuple[UUID, str], CrawlJob] = {}
        self.published: list[TaskEnvelope] = []

    async def healthcheck(self) -> None:
        """Report the in-memory adapter as healthy."""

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
        """Create an idempotent job and publish its initial crawl task."""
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
        self.published.append(
            TaskEnvelope(
                tenant_id=tenant_id,
                job_id=job.id,
                stage=TaskStage.CRAWL,
                idempotency_key=request.idempotency_key,
                payload={"url": site.seed_url, "depth": 0},
            )
        )
        return job

    async def get_job(self, tenant_id: UUID, job_id: UUID) -> CrawlJob:
        """Read a job only inside the tenant namespace."""
        job = self.jobs.get((tenant_id, job_id))
        if job is None:
            raise HTTPException(status_code=404, detail="Job not found")
        return job

    async def list_jobs(self, tenant_id: UUID) -> list[CrawlJob]:
        """List all jobs for a tenant."""
        return [job for job in self.jobs.values() if job.tenant_id == tenant_id]

    async def list_pages(self, tenant_id: UUID, job_id: UUID) -> list[Page]:
        """List all pages crawled for a job."""
        return []

    async def list_findings(self, tenant_id: UUID, job_id: UUID) -> list[Finding]:
        """List all findings recorded for a job."""
        return []

    async def get_site(self, tenant_id: UUID, site_id: UUID) -> Site | None:
        """Get site details."""
        return self.sites.get((tenant_id, site_id))

    async def close(self) -> None:
        """Release no-op in-memory resources."""


class PostgresControlPlane:
    """Production service coordinating PostgreSQL state and Redis task delivery."""

    def __init__(
        self, repository: StorageBackend, queue: TaskQueue, crawler_settings: Any = None
    ) -> None:
        """Initialize the production control-plane service."""
        self.repository = repository
        self.queue = queue
        self.crawler_settings = crawler_settings

    async def healthcheck(self) -> None:
        """Verify PostgreSQL connectivity."""
        await self.repository.healthcheck()

    async def create_site(self, tenant_id: UUID, request: CreateSiteRequest) -> Site:
        """Commit a tenant-scoped site in PostgreSQL."""
        site = Site(
            tenant_id=tenant_id,
            name=request.name,
            seed_url=request.seed_url,
            normalized_url=request.normalized_url,
        )
        async with self.repository.transaction() as transaction:
            await transaction.create_site(site)
        return site

    async def create_job(self, tenant_id: UUID, request: CreateJobRequest) -> CrawlJob:
        """Commit a durable job before publishing its at-least-once task."""
        existing = await self.repository.get_job_by_idempotency(tenant_id, request.idempotency_key)
        if existing is not None:
            return existing
        site = await self.repository.get_site(tenant_id, request.site_id)
        if site is None:
            raise HTTPException(status_code=404, detail="Site not found")
        job = CrawlJob(
            tenant_id=tenant_id,
            site_id=site.id,
            idempotency_key=request.idempotency_key,
            config=request.config,
        )
        max_depth = request.config.get("max_depth")
        if max_depth is None:
            max_depth = self.crawler_settings.max_depth if self.crawler_settings else 3
        max_pages = request.config.get("max_pages")
        if max_pages is None:
            max_pages = self.crawler_settings.max_pages if self.crawler_settings else 1000

        async with self.repository.transaction() as transaction:
            await transaction.create_job(job)
            await transaction.enqueue_frontier(
                tenant_id=tenant_id,
                job_id=job.id,
                url=site.seed_url,
                depth=0,
                max_depth=max_depth,
                max_pages=max_pages,
            )
        await self.queue.publish(
            TaskEnvelope(
                tenant_id=tenant_id,
                job_id=job.id,
                stage=TaskStage.CRAWL,
                idempotency_key=request.idempotency_key,
                payload={"url": site.seed_url, "depth": 0},
            )
        )
        return job

    async def get_job(self, tenant_id: UUID, job_id: UUID) -> CrawlJob:
        """Read a tenant-scoped durable job."""
        job = await self.repository.get_job(tenant_id, job_id)
        if job is None:
            raise HTTPException(status_code=404, detail="Job not found")
        return job

    async def list_jobs(self, tenant_id: UUID) -> list[CrawlJob]:
        """List all jobs for a tenant."""
        return await self.repository.list_jobs(tenant_id)

    async def list_pages(self, tenant_id: UUID, job_id: UUID) -> list[Page]:
        """List all pages crawled for a job."""
        return await self.repository.list_pages(tenant_id, job_id)

    async def list_findings(self, tenant_id: UUID, job_id: UUID) -> list[Finding]:
        """List all findings recorded for a job."""
        return await self.repository.list_findings(tenant_id, job_id)

    async def get_site(self, tenant_id: UUID, site_id: UUID) -> Site | None:
        """Get site details."""
        return await self.repository.get_site(tenant_id, site_id)

    async def close(self) -> None:
        """Close queue and database resources."""
        await self.queue.close()
        await self.repository.close()


class StaticJwtDecoder:
    """Explicit test adapter mapping bearer tokens to verified claims."""

    def __init__(self, claims: dict[str, dict]) -> None:
        """Initialize an isolated token-to-claims mapping."""
        self.claims = claims

    def decode(self, token: str) -> dict:
        """Return pre-verified claims for a configured test token."""
        try:
            return dict(self.claims[token])
        except KeyError as exc:
            raise AuthenticationError("Bearer token is invalid") from exc


def build_enterprise_control_plane() -> PostgresControlPlane:
    """Build the production PostgreSQL + Redis control-plane service."""
    settings = load_settings()
    return PostgresControlPlane(
        PostgresRepository(settings.database),
        RedisTaskQueue(settings.redis),
        settings.crawler,
    )


def create_app(service: ControlPlane, jwt_decoder: JwtDecoder) -> FastAPI:
    """Create an authenticated API with explicitly injected dependencies."""
    bearer = HTTPBearer(auto_error=False)

    @asynccontextmanager
    async def lifespan(_: FastAPI):
        yield
        await service.close()

    application = FastAPI(
        title="Sentinel Web API",
        version="0.1.0",
        docs_url="/docs",
        redoc_url="/redoc",
        lifespan=lifespan,
    )
    application.state.control_plane = service

    async def authenticate(
        credentials: HTTPAuthorizationCredentials | None = Depends(bearer),
    ) -> AuthenticatedPrincipal:
        if credentials is None or credentials.scheme.lower() != "bearer":
            raise HTTPException(status_code=401, detail="Bearer authentication is required")
        try:
            return principal_from_claims(jwt_decoder.decode(credentials.credentials))
        except AuthenticationError as exc:
            import traceback

            print("Authentication failed debug traceback:")
            traceback.print_exc()
            raise HTTPException(
                status_code=401,
                detail=f"Invalid authentication credentials: {exc}",
            ) from exc

    def authorize(permission: Permission):
        async def dependency(
            principal: AuthenticatedPrincipal = Depends(authenticate),
        ) -> AuthenticatedPrincipal:
            try:
                principal.require(permission)
            except AuthorizationError as exc:
                raise HTTPException(status_code=403, detail="Permission denied") from exc
            return principal

        return dependency

    @application.get("/healthz", response_model=HealthResponse, tags=["operations"])
    async def healthz() -> HealthResponse:
        """Return liveness without requiring service dependencies."""
        return HealthResponse(status="ok")

    @application.get("/readyz", response_model=HealthResponse, tags=["operations"])
    async def readyz() -> HealthResponse:
        """Return readiness only when PostgreSQL is reachable."""
        try:
            await service.healthcheck()
        except Exception as exc:
            raise HTTPException(status_code=503, detail="Control plane is not ready") from exc
        return HealthResponse(status="ok")

    @application.post("/api/v1/sites", response_model=Site, status_code=status.HTTP_201_CREATED)
    async def create_site(
        request: CreateSiteRequest,
        principal: AuthenticatedPrincipal = Depends(authorize(Permission.SITES_WRITE)),
    ) -> Site:
        """Register a site in the authenticated principal's tenant."""
        return await service.create_site(principal.tenant_id, request)

    @application.post("/api/v1/jobs", response_model=CrawlJob, status_code=status.HTTP_202_ACCEPTED)
    async def create_job(
        request: CreateJobRequest,
        principal: AuthenticatedPrincipal = Depends(authorize(Permission.JOBS_CREATE)),
    ) -> CrawlJob:
        """Create an idempotent job in the authenticated tenant."""
        return await service.create_job(principal.tenant_id, request)

    @application.get("/api/v1/jobs/{job_id}", response_model=CrawlJob)
    async def get_job(
        job_id: UUID,
        principal: AuthenticatedPrincipal = Depends(authorize(Permission.JOBS_READ)),
    ) -> CrawlJob:
        """Read a job only inside the authenticated tenant context."""
        return await service.get_job(principal.tenant_id, job_id)

    @application.get("/api/v1/jobs", response_model=list[CrawlJob])
    async def list_jobs(
        principal: AuthenticatedPrincipal = Depends(authorize(Permission.JOBS_READ)),
    ) -> list[CrawlJob]:
        """List all jobs inside the authenticated tenant context."""
        return await service.list_jobs(principal.tenant_id)

    @application.get("/api/v1/jobs/{job_id}/pages", response_model=list[Page])
    async def list_pages(
        job_id: UUID,
        principal: AuthenticatedPrincipal = Depends(authorize(Permission.JOBS_READ)),
    ) -> list[Page]:
        """List pages crawled for a job inside the authenticated tenant context."""
        await service.get_job(principal.tenant_id, job_id)
        return await service.list_pages(principal.tenant_id, job_id)

    @application.get("/api/v1/jobs/{job_id}/findings", response_model=list[Finding])
    async def list_findings(
        job_id: UUID,
        principal: AuthenticatedPrincipal = Depends(authorize(Permission.FINDINGS_READ)),
    ) -> list[Finding]:
        """List findings recorded for a job inside the authenticated tenant context."""
        await service.get_job(principal.tenant_id, job_id)
        return await service.list_findings(principal.tenant_id, job_id)

    @application.get("/api/v1/sites/{site_id}", response_model=Site)
    async def get_site(
        site_id: UUID,
        principal: AuthenticatedPrincipal = Depends(authorize(Permission.SITES_READ)),
    ) -> Site:
        """Get site details inside the authenticated tenant context."""
        site = await service.get_site(principal.tenant_id, site_id)
        if site is None:
            raise HTTPException(status_code=404, detail="Site not found")
        return site

    @application.get("/dashboard", response_class=HTMLResponse, include_in_schema=False)
    async def get_dashboard() -> HTMLResponse:
        """Serve the simple web dashboard."""
        return HTMLResponse(content=DASHBOARD_HTML)

    return application


def build_enterprise_app() -> FastAPI:
    """Build the production API and OIDC verifier from validated settings."""
    settings = load_settings()
    return create_app(build_enterprise_control_plane(), OidcJwtDecoder(settings.api))


class _UnconfiguredDecoder:
    def decode(self, token: str) -> dict:
        raise AuthenticationError("OIDC is not configured")


def build_default_app() -> FastAPI:
    """Build the default app, dynamically enabling OIDC if configured."""
    settings = load_settings()
    if settings.api.jwt_issuer and settings.api.jwt_jwks_url:
        decoder = OidcJwtDecoder(settings.api)
    else:
        decoder = _UnconfiguredDecoder()
    return create_app(build_enterprise_control_plane(), decoder)


app = build_default_app()


DASHBOARD_HTML = """<!DOCTYPE html>
<html lang="en" class="h-full bg-slate-50">
<head>
    <meta charset="UTF-8">
    <meta name="viewport" content="width=device-width, initial-scale=1.0">
    <title>Sentinel Web - Dashboard</title>
    <script src="https://cdn.tailwindcss.com"></script>
    <script defer src="https://cdn.jsdelivr.net/npm/alpinejs@3.x.x/dist/cdn.min.js"></script>
</head>
<body class="h-full flex flex-col text-slate-800" x-data="dashboard()">
    <header class="bg-indigo-900 text-white shadow-md">
        <div class="max-w-7xl mx-auto px-4 py-4 flex flex-col sm:flex-row justify-between items-center gap-4">
            <div class="flex items-center gap-3">
                <span class="text-2xl font-bold tracking-tight">Sentinel Web</span>
                <span class="bg-indigo-700 text-indigo-200 text-xs font-semibold px-2.5 py-0.5 rounded-full uppercase tracking-wider">Dashboard</span>
            </div>
            <div class="flex flex-col sm:flex-row items-center gap-3 w-full sm:w-auto">
                <label for="token" class="text-xs text-indigo-200 sr-only">JWT Token</label>
                <input id="token" type="password" placeholder="Enter JWT Bearer Token"
                       x-model="token" @change="saveToken"
                       class="w-full sm:w-64 bg-indigo-800 text-white placeholder-indigo-400 text-sm rounded border-0 py-1.5 px-3 focus:ring-2 focus:ring-white">
                <button @click="loadData" class="w-full sm:w-auto bg-indigo-600 hover:bg-indigo-500 text-white text-sm font-semibold py-1.5 px-4 rounded transition shadow">
                    Refresh
                </button>
            </div>
        </div>
    </header>

    <main class="flex-1 max-w-7xl w-full mx-auto px-4 py-8 flex flex-col gap-8 overflow-hidden">
        <!-- Error alert -->
        <template x-if="error">
            <div class="bg-red-50 border-l-4 border-red-500 p-4 rounded shadow-sm">
                <div class="flex">
                    <div class="flex-shrink-0">
                        <svg class="h-5 w-5 text-red-500" viewBox="0 0 20 20" fill="currentColor">
                            <path fill-rule="evenodd" d="M10 18a8 8 0 100-16 8 8 0 000 16zM8.707 7.293a1 1 0 00-1.414 1.414L8.586 10l-1.293 1.293a1 1 0 101.414 1.414L10 11.414l1.293 1.293a1 1 0 001.414-1.414L11.414 10l1.293-1.293a1 1 0 00-1.414-1.414L10 8.586 8.707 7.293z" clip-rule="evenodd"/>
                        </svg>
                    </div>
                    <div class="ml-3">
                        <p class="text-sm font-medium text-red-800" x-text="error"></p>
                    </div>
                </div>
            </div>
        </template>

        <!-- Main Layout Split -->
        <div class="flex-1 grid grid-cols-1 lg:grid-cols-3 gap-8 min-h-0 overflow-hidden">
            <!-- Left Panel: Job List (1/3 width) -->
            <div class="bg-white rounded-lg shadow border border-slate-200 flex flex-col min-h-0">
                <div class="p-4 border-b border-slate-200 bg-slate-50 rounded-t-lg">
                    <h2 class="text-lg font-bold text-slate-900">Crawl Jobs</h2>
                </div>
                <div class="flex-1 overflow-y-auto divide-y divide-slate-100 min-h-0">
                    <template x-if="jobs.length === 0">
                        <div class="p-8 text-center text-slate-400 text-sm">
                            No jobs found. Provide a valid token and refresh.
                        </div>
                    </template>
                    <template x-for="job in jobs" :key="job.id">
                        <div @click="selectJob(job)"
                             class="p-4 hover:bg-slate-50 cursor-pointer transition flex flex-col gap-2"
                             :class="selectedJob && selectedJob.id === job.id ? 'bg-indigo-50 border-l-4 border-indigo-600' : ''">
                            <div class="flex justify-between items-start gap-2">
                                <span class="font-semibold text-sm text-indigo-900 break-all" x-text="siteNames[job.site_id] || job.site_id"></span>
                                <span class="px-2 py-0.5 text-xs font-semibold rounded-full"
                                      :class="{
                                          'bg-green-100 text-green-800': job.status === 'completed',
                                          'bg-yellow-100 text-yellow-800': job.status === 'running',
                                          'bg-blue-100 text-blue-800': job.status === 'queued',
                                          'bg-red-100 text-red-800': job.status === 'failed' || job.status === 'cancelled'
                                      }"
                                      x-text="job.status"></span>
                            </div>
                            <div class="flex justify-between text-xs text-slate-500">
                                <span>Pages: <strong x-text="job.pages_crawled"></strong></span>
                                <span>Findings: <strong x-text="job.findings_count"></strong></span>
                            </div>
                            <div class="text-[10px] text-slate-400 self-end" x-text="formatDate(job.created_at)"></div>
                        </div>
                    </template>
                </div>
            </div>

            <!-- Right Panel: Selected Job Details (2/3 width) -->
            <div class="lg:col-span-2 bg-white rounded-lg shadow border border-slate-200 flex flex-col min-h-0" x-show="selectedJob">
                <!-- Header of Details -->
                <div class="p-4 border-b border-slate-200 bg-slate-50 rounded-t-lg flex flex-col sm:flex-row justify-between sm:items-center gap-4">
                    <div>
                        <h2 class="text-xl font-bold text-slate-900" x-text="siteNames[selectedJob?.site_id] || 'Job Details'"></h2>
                        <p class="text-xs text-slate-500 mt-1">Job ID: <span x-text="selectedJob?.id"></span></p>
                    </div>
                    <div class="flex border-b border-slate-200 w-full sm:w-auto">
                        <button @click="tab = 'findings'" class="px-4 py-2 text-sm font-semibold border-b-2" :class="tab === 'findings' ? 'border-indigo-600 text-indigo-600' : 'border-transparent text-slate-500 hover:text-slate-700'">Findings</button>
                        <button @click="tab = 'pages'" class="px-4 py-2 text-sm font-semibold border-b-2" :class="tab === 'pages' ? 'border-indigo-600 text-indigo-600' : 'border-transparent text-slate-500 hover:text-slate-700'">Pages Scanned</button>
                    </div>
                </div>

                <!-- Tab Findings Content -->
                <div class="flex-1 flex flex-col min-h-0" x-show="tab === 'findings'">
                    <!-- Filters/Search -->
                    <div class="p-4 border-b border-slate-100 flex flex-col sm:flex-row gap-4 bg-slate-50/50">
                        <div class="flex-1">
                            <input type="text" placeholder="Search findings..." x-model="searchQuery"
                                   class="w-full bg-white border border-slate-300 rounded py-1.5 px-3 text-sm focus:outline-none focus:ring-1 focus:ring-indigo-500">
                        </div>
                        <div class="flex gap-2">
                            <select x-model="filterSeverity" class="bg-white border border-slate-300 rounded py-1.5 px-3 text-sm focus:outline-none focus:ring-1 focus:ring-indigo-500">
                                <option value="all">All Severities</option>
                                <option value="critical">Critical</option>
                                <option value="high">High</option>
                                <option value="medium">Medium</option>
                                <option value="low">Low</option>
                                <option value="info">Info</option>
                            </select>
                        </div>
                    </div>

                    <!-- Findings List -->
                    <div class="flex-1 overflow-y-auto p-4 flex flex-col gap-4 min-h-0">
                        <template x-if="filteredFindings().length === 0">
                            <div class="text-center py-12 text-slate-400 text-sm">No findings match the criteria.</div>
                        </template>

                        <!-- Group findings by severity -->
                        <template x-for="sev in ['critical', 'high', 'medium', 'low', 'info']" :key="sev">
                            <div x-show="getGroupedFindings(sev).length > 0" class="flex flex-col gap-3">
                                <h3 class="text-xs font-bold uppercase tracking-wider flex items-center gap-2 mt-2"
                                    :class="{
                                        'text-red-700': sev === 'critical',
                                        'text-orange-700': sev === 'high',
                                        'text-yellow-700': sev === 'medium',
                                        'text-blue-700': sev === 'low',
                                        'text-slate-500': sev === 'info'
                                    }">
                                    <span class="inline-block w-2.5 h-2.5 rounded-full"
                                          :class="{
                                              'bg-red-500': sev === 'critical',
                                              'bg-orange-500': sev === 'high',
                                              'bg-yellow-500': sev === 'medium',
                                              'bg-blue-500': sev === 'low',
                                              'bg-slate-400': sev === 'info'
                                          }"></span>
                                    <span x-text="sev"></span>
                                    <span class="bg-slate-100 text-slate-600 text-[10px] px-2 py-0.5 rounded-full" x-text="getGroupedFindings(sev).length"></span>
                                </h3>

                                <div class="flex flex-col gap-3 pl-4">
                                    <template x-for="f in getGroupedFindings(sev)" :key="f.id || f.title">
                                        <div class="bg-white border border-slate-200 rounded shadow-sm hover:shadow transition flex flex-col min-w-0" x-data="{ open: false }">
                                            <div @click="open = !open" class="p-3 cursor-pointer flex justify-between items-center gap-4 hover:bg-slate-50 rounded">
                                                <div class="flex-1 min-w-0">
                                                    <span class="text-xs text-slate-400" x-text="f.analyzer"></span>
                                                    <h4 class="font-bold text-sm text-slate-800 break-words" x-text="f.title"></h4>
                                                </div>
                                                <svg class="w-5 h-5 text-slate-400 transition-transform" :class="open ? 'transform rotate-180' : ''" fill="none" viewBox="0 0 24 24" stroke="currentColor">
                                                    <path stroke-linecap="round" stroke-linejoin="round" stroke-width="2" d="M19 9l-7 7-7-7"/>
                                                </svg>
                                            </div>
                                            <div class="p-3 border-t border-slate-100 bg-slate-50/50 flex flex-col gap-3 text-xs" x-show="open">
                                                <div class="flex flex-col gap-1">
                                                    <span class="font-bold text-slate-500">Description</span>
                                                    <p class="text-slate-700 leading-relaxed break-words" x-text="f.description"></p>
                                                </div>
                                                <template x-if="f.evidence">
                                                    <div class="flex flex-col gap-1">
                                                        <span class="font-bold text-slate-500">Evidence</span>
                                                        <pre class="bg-slate-800 text-slate-200 p-2.5 rounded overflow-x-auto text-[11px] leading-tight break-all whitespace-pre-wrap" x-text="f.evidence"></pre>
                                                    </div>
                                                </template>
                                                <div class="flex flex-col gap-1">
                                                    <span class="font-bold text-slate-500">Recommendation</span>
                                                    <p class="text-slate-700 break-words" x-text="f.recommendation"></p>
                                                </div>
                                                <template x-if="f.location">
                                                    <div class="flex justify-between items-center text-slate-400 pt-2 border-t border-slate-100 text-[10px]">
                                                        <span>Location: <code x-text="f.location"></code></span>
                                                    </div>
                                                </template>
                                            </div>
                                        </div>
                                    </template>
                                </div>
                            </div>
                        </template>
                    </div>
                </div>

                <!-- Tab Pages Content -->
                <div class="flex-1 overflow-y-auto min-h-0" x-show="tab === 'pages'">
                    <div class="inline-block min-w-full align-middle">
                        <table class="min-w-full divide-y divide-slate-200">
                            <thead class="bg-slate-50">
                                <tr>
                                    <th class="py-3 px-4 text-left text-xs font-semibold text-slate-500 uppercase tracking-wider">URL</th>
                                    <th class="py-3 px-4 text-center text-xs font-semibold text-slate-500 uppercase tracking-wider">Status</th>
                                    <th class="py-3 px-4 text-center text-xs font-semibold text-slate-500 uppercase tracking-wider">Depth</th>
                                    <th class="py-3 px-4 text-right text-xs font-semibold text-slate-500 uppercase tracking-wider">Scanned At</th>
                                </tr>
                            </thead>
                            <tbody class="divide-y divide-slate-100 bg-white">
                                <template x-if="pages.length === 0">
                                    <tr>
                                        <td colspan="4" class="py-8 text-center text-slate-400 text-sm">No pages crawled yet.</td>
                                    </tr>
                                </template>
                                <template x-for="p in pages" :key="p.id || p.normalized_url">
                                    <tr class="hover:bg-slate-50/50">
                                        <td class="py-3 px-4 text-sm font-medium text-slate-900 max-w-md truncate break-all" :title="p.url" x-text="p.url"></td>
                                        <td class="py-3 px-4 text-center text-sm">
                                            <span class="px-2 py-0.5 text-xs font-semibold rounded-full"
                                                  :class="p.http_status >= 200 && p.http_status < 300 ? 'bg-green-50 text-green-700' : 'bg-red-50 text-red-700'"
                                                  x-text="p.http_status"></span>
                                        </td>
                                        <td class="py-3 px-4 text-center text-sm text-slate-500" x-text="p.depth"></td>
                                        <td class="py-3 px-4 text-right text-xs text-slate-400" x-text="formatDate(p.crawled_at)"></td>
                                    </tr>
                                </template>
                            </tbody>
                        </table>
                    </div>
                </div>
            </div>

            <!-- Pre-selection details state -->
            <div class="lg:col-span-2 bg-white rounded-lg shadow border border-slate-200 flex justify-center items-center p-8 text-slate-400 text-sm" x-show="!selectedJob">
                Select a crawl job from the left panel to inspect details.
            </div>
        </div>
    </main>

    <script>
        function dashboard() {
            return {
                token: localStorage.getItem('sw_token') || '',
                jobs: [],
                selectedJob: null,
                tab: 'findings',
                searchQuery: '',
                filterSeverity: 'all',
                pages: [],
                findings: [],
                siteNames: {},
                error: '',

                init() {
                    if (this.token) {
                        this.loadData();
                    }
                },

                saveToken() {
                    localStorage.setItem('sw_token', this.token);
                    this.loadData();
                },

                async loadData() {
                    this.error = '';
                    if (!this.token) {
                        this.error = 'JWT Token is required to fetch data.';
                        return;
                    }
                    try {
                        const headers = { 'Authorization': `Bearer ${this.token}` };
                        const response = await fetch('/api/v1/jobs', { headers });
                        if (!response.ok) {
                            throw new Error(`Failed to load jobs: ${response.status} ${response.statusText}`);
                        }
                        this.jobs = await response.json();

                        // Load site names for all jobs
                        for (const job of this.jobs) {
                            if (!this.siteNames[job.site_id]) {
                                try {
                                    const siteResponse = await fetch(`/api/v1/sites/${job.site_id}`, { headers });
                                    if (siteResponse.ok) {
                                        const site = await siteResponse.json();
                                        this.siteNames[job.site_id] = site.name;
                                    }
                                } catch (e) {
                                    console.error('Failed to load site', job.site_id, e);
                                }
                            }
                        }
                    } catch (err) {
                        this.error = err.message;
                    }
                },

                async selectJob(job) {
                    this.selectedJob = job;
                    this.tab = 'findings';
                    this.searchQuery = '';
                    this.filterSeverity = 'all';
                    this.pages = [];
                    this.findings = [];
                    this.error = '';

                    const headers = { 'Authorization': `Bearer ${this.token}` };
                    try {
                        const [pagesRes, findingsRes] = await Promise.all([
                            fetch(`/api/v1/jobs/${job.id}/pages`, { headers }),
                            fetch(`/api/v1/jobs/${job.id}/findings`, { headers })
                        ]);
                        if (pagesRes.ok) this.pages = await pagesRes.json();
                        if (findingsRes.ok) this.findings = await findingsRes.json();
                    } catch (err) {
                        this.error = `Failed to load job details: ${err.message}`;
                    }
                },

                filteredFindings() {
                    return this.findings.filter(f => {
                        const matchesSearch = f.title.toLowerCase().includes(this.searchQuery.toLowerCase()) ||
                                              f.description.toLowerCase().includes(this.searchQuery.toLowerCase());
                        const matchesSeverity = this.filterSeverity === 'all' || f.severity.toLowerCase() === this.filterSeverity.toLowerCase();
                        return matchesSearch && matchesSeverity;
                    });
                },

                getGroupedFindings(severity) {
                    return this.filteredFindings().filter(f => f.severity.toLowerCase() === severity.toLowerCase());
                },

                formatDate(dateStr) {
                    if (!dateStr) return '';
                    try {
                        const date = new Date(dateStr);
                        return date.toLocaleString();
                    } catch (e) {
                        return dateStr;
                    }
                }
            }
        }
    </script>
</body>
</html>
"""
