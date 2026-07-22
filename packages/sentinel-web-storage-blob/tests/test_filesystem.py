from uuid import uuid4

import pytest
from sentinel_web_config import BlobSettings
from sentinel_web_storage import StorageError
from sentinel_web_storage_blob import FilesystemBlobStore


@pytest.mark.asyncio
async def test_filesystem_blob_round_trip_is_tenant_scoped(tmp_path) -> None:
    tenant_id = uuid4()
    store = FilesystemBlobStore(BlobSettings(backend="filesystem", filesystem_path=tmp_path))

    result = await store.put(
        tenant_id,
        "jobs/job-1/raw.html",
        b"<html>safe</html>",
        content_type="text/html",
    )

    assert result.object_key.startswith(f"tenants/{tenant_id}/")
    assert result.size_bytes == 17
    assert await store.get(tenant_id, "jobs/job-1/raw.html") == b"<html>safe</html>"
    with pytest.raises(StorageError):
        await store.get(uuid4(), "jobs/job-1/raw.html")


@pytest.mark.asyncio
async def test_filesystem_blob_is_immutable(tmp_path) -> None:
    tenant_id = uuid4()
    store = FilesystemBlobStore(BlobSettings(backend="filesystem", filesystem_path=tmp_path))
    await store.put(tenant_id, "report.json", b"one", content_type="application/json")

    with pytest.raises(StorageError, match="collision"):
        await store.put(tenant_id, "report.json", b"two", content_type="application/json")


@pytest.mark.asyncio
@pytest.mark.parametrize("key", ["../secret", "a/../../secret", "", "/../secret"])
async def test_filesystem_blob_rejects_unsafe_keys(tmp_path, key: str) -> None:
    store = FilesystemBlobStore(BlobSettings(backend="filesystem", filesystem_path=tmp_path))

    with pytest.raises(StorageError):
        await store.put(uuid4(), key, b"x", content_type="text/plain")
