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


def test_windows_extended_drive_is_only_a_spelling_change():
    from pathlib import PureWindowsPath as Win

    from geo.infrastructure.storage.local_store import same_location

    path = Win(r"C:\work\tenant\raw")
    assert same_location(path, Win(r"\\?\C:\work\tenant\raw"))
    for other in (
        r"\\?\D:\work\tenant\raw",
        r"\\?\C:\work\tenant2\raw",
        r"\\?\C:\other\tenant\raw",
        r"\\server\share\tenant\raw",
        r"\\.\C:\work\tenant\raw",
    ):
        assert not same_location(path, Win(other))


def test_concurrent_stores_share_immutable_first_publication(tmp_path: Path):
    from threading import Barrier
    from time import sleep

    for _ in range(8):
        key = ObjectKey(uuid4(), uuid4(), "raw")
        barrier = Barrier(4, timeout=10)

        def put(index, key=key, barrier=barrier):
            store = LocalStore(tmp_path, key.tenant_id)
            barrier.wait()
            if index:
                sleep(0.0001 * index)
            return store.put_bytes(key, b"synthetic", "text/plain")

        with ThreadPoolExecutor(4) as pool:
            versions = list(pool.map(put, range(4)))
        assert all(info == versions[0] for info in versions)
        assert LocalStore(tmp_path, key.tenant_id).get_bytes(key) == b"synthetic"
