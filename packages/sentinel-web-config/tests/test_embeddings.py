from pathlib import Path

import pytest
from pydantic import ValidationError
from sentinel_web_config import (
    EmbeddingSettings,
    embedding_settings_from_env,
    embedding_settings_from_yaml,
)


def test_defaults_keep_embeddings_offline() -> None:
    settings = EmbeddingSettings()

    assert settings.enabled is False
    assert settings.base_url is None
    assert settings.api_key.get_secret_value() == ""


def test_validation_fails_when_enabled_without_required_fields() -> None:
    with pytest.raises(ValidationError, match="base_url is required"):
        EmbeddingSettings(enabled=True, model="openai/text-embedding-3-small")

    with pytest.raises(ValidationError, match="model is required"):
        EmbeddingSettings(enabled=True, base_url="http://localhost:20128")


def test_loads_9router_environment() -> None:
    settings = embedding_settings_from_env(
        {
            "SENTINEL_EMBEDDINGS_ENABLED": "true",
            "NINEROUTER_URL": "http://localhost:20128/",
            "NINEROUTER_KEY": " secret ",
            "SENTINEL_EMBEDDING_MODEL": " openai/text-embedding-3-small ",
            "SENTINEL_EMBEDDING_DIMENSIONS": "256",
            "SENTINEL_EMBEDDING_TIMEOUT": "12.5",
            "SENTINEL_EMBEDDING_MAX_BATCH_SIZE": "16",
        }
    )

    assert settings.enabled is True
    assert str(settings.base_url).rstrip("/") == "http://localhost:20128"
    assert settings.api_key.get_secret_value() == "secret"
    assert settings.model == "openai/text-embedding-3-small"
    assert settings.dimensions == 256
    assert settings.timeout == 12.5
    assert settings.max_batch_size == 16


def test_loads_embeddings_yaml_section(tmp_path: Path) -> None:
    config_path = tmp_path / "sentinel.yaml"
    config_path.write_text(
        """
embeddings:
  enabled: true
  base_url: http://router:20128/
  model: voyage-ai/voyage-3
  max_batch_size: 8
""",
        encoding="utf-8",
    )

    settings = embedding_settings_from_yaml(config_path)

    assert str(settings.base_url).rstrip("/") == "http://router:20128"
    assert settings.model == "voyage-ai/voyage-3"
    assert settings.max_batch_size == 8


def test_rejects_non_mapping_yaml_section(tmp_path: Path) -> None:
    config_path = tmp_path / "sentinel.yaml"
    config_path.write_text("embeddings: enabled\n", encoding="utf-8")

    with pytest.raises(ValueError, match="must be a mapping"):
        embedding_settings_from_yaml(config_path)


def test_rejects_invalid_limits() -> None:
    with pytest.raises(ValidationError):
        EmbeddingSettings(timeout=0)

    with pytest.raises(ValidationError):
        EmbeddingSettings(max_batch_size=0)


def test_rejects_extra_keys() -> None:
    with pytest.raises(ValidationError):
        EmbeddingSettings(extra_field="rejected")
