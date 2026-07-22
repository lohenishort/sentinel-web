"""Strict deployment-profile configuration for Sentinel Web."""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any, Literal

import yaml
from pydantic import BaseModel, ConfigDict, Field, SecretStr, model_validator

from .embeddings import EmbeddingSettings


class CrawlerSettings(BaseModel):
    """Validated crawler behavior and resource limits."""

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    workers: int = Field(default=5, ge=1, le=50)
    timeout: float = Field(default=30.0, gt=0, le=300)
    max_depth: int = Field(default=3, ge=0, le=100)
    max_pages: int = Field(default=1000, ge=1, le=1_000_000)
    max_redirects: int = Field(default=10, ge=0, le=20)
    max_retries: int = Field(default=3, ge=0, le=10)
    same_domain_only: bool = True
    robots_policy: Literal["comply", "ignore"] = "comply"
    user_agent: str = "SentinelWeb/0.1"
    request_delay: float = Field(default=0.0, ge=0)
    max_response_bytes: int = Field(default=10_485_760, gt=0)


class DatabaseSettings(BaseModel):
    """Production PostgreSQL or offline SQLite connection settings."""

    model_config = ConfigDict(extra="forbid")

    url: str = "postgresql+asyncpg://sentinel:sentinel@localhost:5432/sentinel_web"
    pool_size: int = Field(default=10, ge=1, le=100)
    max_overflow: int = Field(default=20, ge=0, le=200)
    pool_timeout: float = Field(default=30.0, gt=0)
    statement_timeout: float = Field(default=30.0, gt=0)

    @property
    def is_postgres(self) -> bool:
        """Return whether this configuration targets PostgreSQL."""
        return self.url.startswith(("postgresql://", "postgresql+asyncpg://"))


class RedisSettings(BaseModel):
    """Redis transport, cache, and lease settings."""

    model_config = ConfigDict(extra="forbid")

    url: str = "redis://localhost:6379/0"
    queue_prefix: str = "sentinel"
    socket_timeout: float = Field(default=5.0, gt=0)
    lease_ttl_seconds: int = Field(default=60, ge=10, le=3600)


class BlobSettings(BaseModel):
    """S3-compatible enterprise or filesystem offline artifact settings."""

    model_config = ConfigDict(extra="forbid")

    backend: Literal["s3", "filesystem"] = "s3"
    endpoint: str = "http://localhost:9000"
    bucket: str = "sentinel-web-artifacts"
    region: str = "us-east-1"
    access_key: SecretStr = Field(default_factory=lambda: SecretStr(""))
    secret_key: SecretStr = Field(default_factory=lambda: SecretStr(""))
    filesystem_path: Path = Path(".sentinel/artifacts")
    encryption: str | None = None


class ApiSettings(BaseModel):
    """FastAPI control-plane security and operational limits."""

    model_config = ConfigDict(extra="forbid")

    host: str = "127.0.0.1"
    port: int = Field(default=8000, ge=1, le=65535)
    public_base_url: str = "http://127.0.0.1:8000"
    cors_origins: list[str] = Field(default_factory=list)
    request_body_limit_bytes: int = Field(default=10_485_760, gt=0)
    rate_limit_per_minute: int = Field(default=600, ge=1)
    jwt_issuer: str = ""
    jwt_audience: str = "sentinel-web"
    jwt_jwks_url: str = ""
    service_secret: SecretStr = Field(default_factory=lambda: SecretStr(""))


class WorkerSettings(BaseModel):
    """Distributed worker execution and retry controls."""

    model_config = ConfigDict(extra="forbid")

    concurrency: int = Field(default=4, ge=1, le=256)
    queues: list[str] = Field(
        default_factory=lambda: ["crawl", "parse", "index", "analyze", "report"]
    )
    max_attempts: int = Field(default=5, ge=1, le=20)
    retry_backoff_seconds: float = Field(default=5.0, gt=0)
    heartbeat_seconds: int = Field(default=15, ge=5, le=300)


class StorageSettings(BaseModel):
    """Compatibility settings for the offline filesystem adapter."""

    model_config = ConfigDict(extra="forbid")

    database_path: Path = Path(".sentinel/sentinel.db")
    search_index_path: Path = Path(".sentinel/search")


class ReporterSettings(BaseModel):
    """Report output behavior."""

    model_config = ConfigDict(extra="forbid")

    output_dir: Path = Path("reports")
    formats: list[str] = Field(default_factory=lambda: ["html", "json", "markdown"])


class SentinelSettings(BaseModel):
    """Complete enterprise or offline application settings."""

    model_config = ConfigDict(extra="forbid")

    profile: Literal["enterprise", "offline"] = "enterprise"
    tenant_required: bool = True
    crawler: CrawlerSettings = Field(default_factory=CrawlerSettings)
    database: DatabaseSettings = Field(default_factory=DatabaseSettings)
    redis: RedisSettings = Field(default_factory=RedisSettings)
    blobs: BlobSettings = Field(default_factory=BlobSettings)
    api: ApiSettings = Field(default_factory=ApiSettings)
    workers: WorkerSettings = Field(default_factory=WorkerSettings)
    storage: StorageSettings = Field(default_factory=StorageSettings)
    reporter: ReporterSettings = Field(default_factory=ReporterSettings)
    embeddings: EmbeddingSettings = Field(default_factory=EmbeddingSettings)
    enabled_analyzers: list[str] = Field(
        default_factory=lambda: ["seo", "security", "integrity", "historical", "link"]
    )

    @model_validator(mode="after")
    def validate_profile(self) -> "SentinelSettings":
        """Apply profile invariants once at the root configuration boundary."""
        if self.profile == "enterprise":
            if not self.database.is_postgres:
                raise ValueError("enterprise profile requires a PostgreSQL database URL")
            if self.blobs.backend != "s3":
                raise ValueError("enterprise profile requires S3-compatible blob storage")
            if not self.tenant_required:
                raise ValueError("enterprise profile requires tenant isolation")
        else:
            if self.tenant_required:
                raise ValueError("offline profile must not require an authenticated tenant")
            if self.blobs.backend != "filesystem":
                raise ValueError("offline profile requires filesystem blob storage")
        return self


def load_settings(
    config_path: str | Path | None = None,
    overrides: Mapping[str, Any] | None = None,
    environ: Mapping[str, str] | None = None,
) -> SentinelSettings:
    """Load settings with CLI overrides > YAML > environment > defaults."""
    values = os.environ if environ is None else environ
    data = _environment_data(values)
    if config_path is not None:
        data = _deep_merge(data, _yaml_data(config_path))
    if overrides:
        data = _deep_merge(data, dict(overrides))
    return SentinelSettings.model_validate(data)


def _yaml_data(path: str | Path) -> dict[str, Any]:
    with Path(path).open(encoding="utf-8") as stream:
        document = yaml.safe_load(stream) or {}
    if not isinstance(document, dict):
        raise ValueError("The YAML configuration must be a mapping")
    return document


def _environment_data(environ: Mapping[str, str]) -> dict[str, Any]:
    profile = environ.get("SENTINEL_PROFILE", "enterprise")
    data: dict[str, Any] = {"profile": profile}
    if profile == "offline":
        data["tenant_required"] = False
        data["database"] = {"url": "sqlite:///.sentinel/sentinel.db"}
        data["blobs"] = {"backend": "filesystem"}

    database: dict[str, Any] = {}
    if value := environ.get("SENTINEL_DATABASE_URL"):
        database["url"] = value
    if database:
        data["database"] = database

    redis: dict[str, Any] = {}
    if value := environ.get("SENTINEL_REDIS_URL"):
        redis["url"] = value
    if redis:
        data["redis"] = redis

    blobs: dict[str, Any] = {}
    for field_name, env_name in (
        ("backend", "SENTINEL_BLOB_BACKEND"),
        ("endpoint", "S3_ENDPOINT"),
        ("bucket", "S3_BUCKET"),
        ("region", "S3_REGION"),
        ("filesystem_path", "SENTINEL_ARTIFACT_PATH"),
        ("encryption", "SENTINEL_BLOB_ENCRYPTION"),
    ):
        if value := environ.get(env_name):
            blobs[field_name] = value
    for field_name, env_name in (
        ("access_key", "S3_ACCESS_KEY"),
        ("secret_key", "S3_SECRET_KEY"),
    ):
        if value := environ.get(env_name):
            blobs[field_name] = value
    if blobs:
        data["blobs"] = blobs

    api: dict[str, Any] = {}
    for field_name, env_name in (
        ("host", "SENTINEL_API_HOST"),
        ("public_base_url", "SENTINEL_API_PUBLIC_URL"),
        ("jwt_issuer", "SENTINEL_JWT_ISSUER"),
        ("jwt_audience", "SENTINEL_JWT_AUDIENCE"),
        ("jwt_jwks_url", "SENTINEL_JWT_JWKS_URL"),
    ):
        if value := environ.get(env_name):
            api[field_name] = value
    if value := environ.get("SENTINEL_API_PORT"):
        api["port"] = value
    if value := environ.get("SENTINEL_SERVICE_SECRET"):
        api["service_secret"] = value
    if api:
        data["api"] = api

    embedding_values: dict[str, Any] = {
        "enabled": environ.get("SENTINEL_EMBEDDINGS_ENABLED", "false"),
        "base_url": environ.get("NINEROUTER_URL") or None,
        "api_key": environ.get("NINEROUTER_KEY", ""),
        "model": environ.get("SENTINEL_EMBEDDING_MODEL", ""),
    }
    for field_name, env_name in (
        ("dimensions", "SENTINEL_EMBEDDING_DIMENSIONS"),
        ("timeout", "SENTINEL_EMBEDDING_TIMEOUT"),
        ("max_batch_size", "SENTINEL_EMBEDDING_MAX_BATCH_SIZE"),
    ):
        if value := environ.get(env_name):
            embedding_values[field_name] = value
    data["embeddings"] = embedding_values
    return data


def _deep_merge(base: dict[str, Any], overlay: dict[str, Any]) -> dict[str, Any]:
    merged = dict(base)
    for key, value in overlay.items():
        if isinstance(value, dict) and isinstance(merged.get(key), dict):
            merged[key] = _deep_merge(merged[key], value)
        elif value is not None:
            merged[key] = value
    return merged
