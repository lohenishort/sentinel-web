"""Versioned FastAPI control-plane application."""

from __future__ import annotations

from contextlib import asynccontextmanager
from typing import Protocol
from uuid import UUID

from fastapi import Depends, FastAPI, HTTPException, status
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
from sentinel_web_models import CrawlJob, Site, TaskEnvelope, TaskStage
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

    async def close(self) -> None:
        """Release no-op in-memory resources."""


class PostgresControlPlane:
    """Production service coordinating PostgreSQL state and Redis task delivery."""

    def __init__(self, repository: StorageBackend, queue: TaskQueue) -> None:
        """Initialize the production control-plane service."""
        self.repository = repository
        self.queue = queue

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
        existing = await self.repository.get_job_by_idempotency(
            tenant_id, request.idempotency_key
        )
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
        async with self.repository.transaction() as transaction:
            await transaction.create_job(job)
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
        principal: AuthenticatedPrincipal = Depends(
            authorize(Permission.SITES_WRITE)
        ),
    ) -> Site:
        """Register a site in the authenticated principal's tenant."""
        return await service.create_site(principal.tenant_id, request)

    @application.post("/api/v1/jobs", response_model=CrawlJob, status_code=status.HTTP_202_ACCEPTED)
    async def create_job(
        request: CreateJobRequest,
        principal: AuthenticatedPrincipal = Depends(
            authorize(Permission.JOBS_CREATE)
        ),
    ) -> CrawlJob:
        """Create an idempotent job in the authenticated tenant."""
        return await service.create_job(principal.tenant_id, request)

    @application.get("/api/v1/jobs/{job_id}", response_model=CrawlJob)
    async def get_job(
        job_id: UUID,
        principal: AuthenticatedPrincipal = Depends(
            authorize(Permission.JOBS_READ)
        ),
    ) -> CrawlJob:
        """Read a job only inside the authenticated tenant context."""
        return await service.get_job(principal.tenant_id, job_id)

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
