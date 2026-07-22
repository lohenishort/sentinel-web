"""Configuration for optional semantic embeddings."""

from __future__ import annotations

import os
from collections.abc import Mapping
from pathlib import Path
from typing import Any

import yaml
from pydantic import AnyHttpUrl, BaseModel, ConfigDict, Field, SecretStr, model_validator


class EmbeddingSettings(BaseModel):
    """Settings for an optional OpenAI-compatible embedding service.

    Embeddings are disabled by default, so normal Sentinel Web runs never
    perform network I/O unless the feature is explicitly enabled.
    """

    model_config = ConfigDict(extra="forbid", str_strip_whitespace=True)

    enabled: bool = False
    base_url: AnyHttpUrl | None = None
    api_key: SecretStr = Field(default_factory=lambda: SecretStr(""))
    model: str = ""
    dimensions: int | None = Field(default=None, gt=0)
    timeout: float = Field(default=30.0, gt=0)
    max_batch_size: int = Field(default=32, gt=0)

    @model_validator(mode="after")
    def validate_enabled_provider(self) -> "EmbeddingSettings":
        """Require connection details only when embeddings are enabled."""
        if self.enabled and self.base_url is None:
            raise ValueError("base_url is required when embeddings are enabled")
        if self.enabled and not self.model:
            raise ValueError("model is required when embeddings are enabled")
        return self


def embedding_settings_from_env(
    environ: Mapping[str, str] | None = None,
) -> EmbeddingSettings:
    """Build embedding settings from Sentinel and 9Router environment variables."""
    values = os.environ if environ is None else environ
    raw: dict[str, Any] = {
        "enabled": values.get("SENTINEL_EMBEDDINGS_ENABLED", "false"),
        "base_url": values.get("NINEROUTER_URL") or None,
        "api_key": values.get("NINEROUTER_KEY", ""),
        "model": values.get("SENTINEL_EMBEDDING_MODEL", ""),
    }
    for field_name, env_name in (
        ("dimensions", "SENTINEL_EMBEDDING_DIMENSIONS"),
        ("timeout", "SENTINEL_EMBEDDING_TIMEOUT"),
        ("max_batch_size", "SENTINEL_EMBEDDING_MAX_BATCH_SIZE"),
    ):
        value = values.get(env_name, "").strip()
        if value:
            raw[field_name] = value
    return EmbeddingSettings.model_validate(raw)


def embedding_settings_from_yaml(path: str | Path) -> EmbeddingSettings:
    """Load an ``embeddings`` mapping from a YAML configuration file."""
    with Path(path).open(encoding="utf-8") as stream:
        document = yaml.safe_load(stream) or {}
    if not isinstance(document, dict):
        raise ValueError("The YAML configuration must be a mapping")
    section = document.get("embeddings", {})
    if not isinstance(section, dict):
        raise ValueError("The embeddings YAML section must be a mapping")
    return EmbeddingSettings.model_validate(section)
