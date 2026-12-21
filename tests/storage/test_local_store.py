from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

import pytest

from geo.infrastructure.storage.local_store import LocalStore
from geo.infrastructure.storage.object_store import ObjectKey, StorageError


def test_local_roundtrip_idempotency_and_tamper_detection(tmp_path: Path) -> None:
    key = ObjectKey(uuid4(), uuid4(), "raw")
    store = LocalStore(tmp_path, key.tenant_id)
    assert not store.exists(key)

    def put(_: int):
        return store.put_bytes(key, b"fixture", "text/plain")

    with ThreadPoolExecutor(2) as pool:
        first, second = pool.map(put, range(2))
    assert first == second == store.head(key)
    assert first.length == 7 and first.sha256 == sha256(b"fixture").hexdigest()
    assert store.get_bytes(key) == b"fixture"
    with pytest.raises(StorageError):
        store.put_bytes(key, b"changed", "text/plain")
    (tmp_path / key.path / "payload").write_bytes(b"fixturE")
    with pytest.raises(StorageError):
        store.get_bytes(key)
    store.delete(key)
    assert not store.exists(key)


def test_local_backend_scopes_keys_to_tenant(tmp_path: Path) -> None:
    key = ObjectKey(uuid4(), uuid4(), "raw")
    foreign = LocalStore(tmp_path, uuid4())
    for operation in (foreign.get_bytes, foreign.exists, foreign.head, foreign.delete):
        with pytest.raises(StorageError):
            operation(key)
    local = LocalStore(tmp_path, key.tenant_id)
    info = local.put_bytes(key, b"fixture", "text/plain")
    other_key = ObjectKey(foreign.tenant_id, key.root_family_id, key.name)
    assert foreign.put_bytes(other_key, b"other", "text/plain").uri != info.uri
