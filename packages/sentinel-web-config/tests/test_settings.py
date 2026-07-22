from pathlib import Path

import pytest
from pydantic import ValidationError
from sentinel_web_config import load_settings


ENTERPRISE_ENV = {
    "SENTINEL_PROFILE": "enterprise",
    "SENTINEL_DATABASE_URL": "postgresql+asyncpg://app:secret@db/sentinel",
    "SENTINEL_BLOB_BACKEND": "s3",
    "S3_ENDPOINT": "http://minio:9000",
    "S3_BUCKET": "artifacts",
    "S3_ACCESS_KEY": "access",
    "S3_SECRET_KEY": "secret",
}


def test_enterprise_defaults_are_production_oriented() -> None:
    settings = load_settings(environ=ENTERPRISE_ENV)

    assert settings.profile == "enterprise"
    assert settings.database.is_postgres is True
    assert settings.blobs.backend == "s3"
    assert settings.tenant_required is True


def test_offline_profile_switches_all_required_adapters() -> None:
    settings = load_settings(environ={"SENTINEL_PROFILE": "offline"})

    assert settings.profile == "offline"
    assert settings.tenant_required is False
    assert settings.database.url.startswith("sqlite://")
    assert settings.blobs.backend == "filesystem"


def test_enterprise_rejects_sqlite() -> None:
    with pytest.raises(ValidationError, match="PostgreSQL"):
        load_settings(
            overrides={"database": {"url": "sqlite:///local.db"}},
            environ=ENTERPRISE_ENV,
        )


def test_enterprise_rejects_filesystem_blobs() -> None:
    with pytest.raises(ValidationError, match="S3-compatible"):
        load_settings(
            overrides={"blobs": {"backend": "filesystem"}},
            environ=ENTERPRISE_ENV,
        )


def test_cli_overrides_yaml(tmp_path: Path) -> None:
    config_path = tmp_path / "sentinel.yaml"
    config_path.write_text(
        """
profile: enterprise
database:
  url: postgresql+asyncpg://yaml:secret@db/sentinel
blobs:
  backend: s3
  bucket: yaml-bucket
crawler:
  workers: 5
""",
        encoding="utf-8",
    )
    settings = load_settings(
        config_path=config_path,
        overrides={"crawler": {"workers": 10}},
        environ=ENTERPRISE_ENV,
    )

    assert settings.crawler.workers == 10
    assert settings.blobs.bucket == "yaml-bucket"


def test_unknown_settings_are_rejected() -> None:
    with pytest.raises(ValidationError):
        load_settings(overrides={"not_a_setting": True}, environ=ENTERPRISE_ENV)
