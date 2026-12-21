"""Mock transport contract only. No cloud credentials or network."""

from datetime import UTC, datetime
from io import BytesIO
from pathlib import Path
from types import SimpleNamespace
from uuid import uuid4

import pytest

from geo.infrastructure.storage.cos_store import CosStore
from geo.infrastructure.storage.local_store import LocalStore
from geo.infrastructure.storage.object_store import ObjectKey, StorageError


class MockError(Exception):
    def __init__(self, status: int, code: str = "") -> None:
        self.response = {
            "ResponseMetadata": {"HTTPStatusCode": status},
            "Error": {"Code": code},
        }


class MockS3:
    def __init__(self, *, tencent: bool = False) -> None:
        self.objects: dict = {}
        self.tencent = tencent
        self.versioning: dict = {}
        self.handler = None
        self.meta = SimpleNamespace(events=SimpleNamespace(register=self.register))

    def register(self, event, handler) -> None:
        assert event == "before-sign.s3.PutObject"
        self.handler = handler

    def get_bucket_versioning(self, **kwargs):
        return self.versioning

    def put_object(
        self, *, Bucket, Key, Body, ContentType, Metadata, **conditions
    ) -> None:
        if self.tencent:
            request = SimpleNamespace(headers={})
            self.handler(request)
            assert request.headers["x-cos-forbid-overwrite"] == "true"
        else:
            assert conditions == {"IfNoneMatch": "*"}
        if (Bucket, Key) in self.objects:
            raise (
                MockError(409, "FileAlreadyExists") if self.tencent else MockError(412)
            )
        self.objects[Bucket, Key] = {
            "data": Body,
            "ContentType": ContentType,
            "ContentLength": len(Body),
            "LastModified": datetime.now(UTC),
            "Metadata": Metadata,
        }

    def head_object(self, *, Bucket, Key):
        try:
            return self.objects[Bucket, Key]
        except KeyError:
            raise MockError(404) from None

    def get_object(self, **location):
        item = self.head_object(**location)
        return {**item, "Body": BytesIO(item["data"])}

    def delete_object(self, *, Bucket, Key):
        self.objects.pop((Bucket, Key), None)


@pytest.mark.parametrize("backend", ["local", "mock_s3", "mock_cos"])
def test_immutable_put_parity(tmp_path: Path, backend: str) -> None:
    key = ObjectKey(uuid4(), uuid4(), "raw")
    if backend == "local":
        store = LocalStore(tmp_path, key.tenant_id)
    else:
        tencent = backend == "mock_cos"
        store = CosStore(
            MockS3(tencent=tencent), "fixture", key.tenant_id, tencent=tencent
        )
    assert not store.exists(key)
    info = store.put_bytes(key, b"fixture", "text/plain")
    assert store.exists(key) and store.get_bytes(key) == b"fixture"
    assert info == store.head(key) == store.put_bytes(key, b"fixture", "text/plain")
    assert info.length == 7
    with pytest.raises(StorageError):
        store.put_bytes(key, b"another", "text/plain")
    with pytest.raises(StorageError):
        store.get_bytes(ObjectKey(uuid4(), key.root_family_id, key.name))
    store.delete(key)
    assert not store.exists(key)


def test_mock_cos_rejects_versioned_bucket() -> None:
    key = ObjectKey(uuid4(), uuid4(), "raw")
    client = MockS3(tencent=True)
    client.versioning = {"Status": "Enabled"}
    store = CosStore(client, "fixture", key.tenant_id, tencent=True)
    with pytest.raises(StorageError):
        store.put_bytes(key, b"fixture", "text/plain")
    assert not client.objects
