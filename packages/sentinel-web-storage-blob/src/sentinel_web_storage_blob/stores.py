"""Tenant-safe immutable filesystem and S3-compatible artifact stores."""

from __future__ import annotations

import hashlib
import io
from uuid import UUID

from sentinel_web_config import BlobSettings
from sentinel_web_models import StoredBlob
from sentinel_web_storage import StorageError


class FilesystemBlobStore:
    """Offline blob store using tenant-prefixed, content-addressed paths."""

    def __init__(self, settings: BlobSettings) -> None:
        """Initialize the offline filesystem adapter."""
        if settings.backend != "filesystem":
            raise ValueError("FilesystemBlobStore requires filesystem blob settings")
        self.root = settings.filesystem_path
        self.encryption = settings.encryption

    async def put(
        self,
        tenant_id: UUID,
        key: str,
        content: bytes,
        *,
        content_type: str,
    ) -> StoredBlob:
        """Write bytes atomically and return checksum metadata."""
        object_key = _safe_key(tenant_id, key)
        target = self.root / object_key
        target.parent.mkdir(parents=True, exist_ok=True)
        digest = hashlib.sha256(content).hexdigest()
        if target.exists():
            existing = target.read_bytes()
            if existing != content:
                raise StorageError(f"Immutable artifact collision at {object_key}")
            return StoredBlob(object_key, digest, len(content), content_type, self.encryption)
        temporary = target.with_suffix(f"{target.suffix}.tmp-{digest[:12]}")
        temporary.write_bytes(content)
        temporary.replace(target)
        return StoredBlob(object_key, digest, len(content), content_type, self.encryption)

    async def get(self, tenant_id: UUID, key: str) -> bytes:
        """Read tenant-scoped bytes."""
        target = self.root / _safe_key(tenant_id, key)
        try:
            return target.read_bytes()
        except FileNotFoundError as exc:
            raise StorageError(f"Artifact does not exist: {key}") from exc

    async def delete(self, tenant_id: UUID, key: str) -> None:
        """Delete an artifact only within the tenant's namespace."""
        target = self.root / _safe_key(tenant_id, key)
        try:
            target.unlink()
        except FileNotFoundError:
            return

    async def close(self) -> None:
        """Filesystem adapter has no persistent resources."""


class S3BlobStore:
    """S3-compatible implementation; aioboto3 client is created per operation."""

    def __init__(self, settings: BlobSettings) -> None:
        """Initialize the S3-compatible enterprise adapter."""
        if settings.backend != "s3":
            raise ValueError("S3BlobStore requires s3 blob settings")
        self.settings = settings
        self._session = None

    async def put(
        self,
        tenant_id: UUID,
        key: str,
        content: bytes,
        *,
        content_type: str,
    ) -> StoredBlob:
        """Upload immutable bytes with checksum and encryption metadata."""
        import aioboto3

        object_key = _safe_key(tenant_id, key)
        digest = hashlib.sha256(content).hexdigest()
        session = aioboto3.Session()
        kwargs = {
            "Bucket": self.settings.bucket,
            "Key": object_key,
            "Body": io.BytesIO(content),
            "ContentType": content_type,
            "Metadata": {"sha256": digest, "tenant-id": str(tenant_id)},
        }
        if self.settings.encryption:
            kwargs["ServerSideEncryption"] = self.settings.encryption
        async with session.client(
            "s3",
            endpoint_url=self.settings.endpoint,
            region_name=self.settings.region,
            aws_access_key_id=self.settings.access_key.get_secret_value(),
            aws_secret_access_key=self.settings.secret_key.get_secret_value(),
        ) as client:
            await client.put_object(**kwargs)
        return StoredBlob(object_key, digest, len(content), content_type, self.settings.encryption)

    async def get(self, tenant_id: UUID, key: str) -> bytes:
        """Download tenant-scoped bytes."""
        import aioboto3

        session = aioboto3.Session()
        async with session.client(
            "s3",
            endpoint_url=self.settings.endpoint,
            region_name=self.settings.region,
            aws_access_key_id=self.settings.access_key.get_secret_value(),
            aws_secret_access_key=self.settings.secret_key.get_secret_value(),
        ) as client:
            response = await client.get_object(
                Bucket=self.settings.bucket,
                Key=_safe_key(tenant_id, key),
            )
            return await response["Body"].read()

    async def delete(self, tenant_id: UUID, key: str) -> None:
        """Delete tenant-scoped bytes."""
        import aioboto3

        session = aioboto3.Session()
        async with session.client(
            "s3",
            endpoint_url=self.settings.endpoint,
            region_name=self.settings.region,
            aws_access_key_id=self.settings.access_key.get_secret_value(),
            aws_secret_access_key=self.settings.secret_key.get_secret_value(),
        ) as client:
            await client.delete_object(Bucket=self.settings.bucket, Key=_safe_key(tenant_id, key))

    async def close(self) -> None:
        """S3 sessions are scoped to operations and need no close action."""


def _safe_key(tenant_id: UUID, key: str) -> str:
    """Prevent traversal and force all objects below a tenant prefix."""
    clean = key.replace("\\", "/").lstrip("/")
    parts = [part for part in clean.split("/") if part not in ("", ".")]
    if any(part == ".." for part in parts) or not parts:
        raise StorageError("Artifact key must be a non-empty relative path")
    return f"tenants/{tenant_id}/" + "/".join(parts)
