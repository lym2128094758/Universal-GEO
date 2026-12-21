from uuid import uuid4

import pytest

from geo.infrastructure.storage.object_store import ObjectKey, StorageError


@pytest.mark.parametrize("name", ["../x", "a/b", "a\\b", "..", "C:stream"])
def test_object_key_denies_path_injection(name: str) -> None:
    with pytest.raises(StorageError):
        ObjectKey(uuid4(), uuid4(), name)
