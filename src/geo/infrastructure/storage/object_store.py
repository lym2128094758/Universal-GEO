"""Immutable object storage scoped to one tenant."""

import re
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from typing import Protocol
from uuid import UUID


class StorageError(Exception):
    """Storage is missing, unavailable, or failed integrity checks."""


@dataclass(frozen=True)
class ObjectKey:
    tenant_id: UUID
    root_family_id: UUID
    name: str

    def __post_init__(self) -> None:
        if not isinstance(self.tenant_id, UUID) or not isinstance(
            self.root_family_id, UUID
        ):
            raise StorageError("Invalid object scope.")
        if not re.fullmatch(r"[a-z0-9][a-z0-9_-]{0,127}", self.name):
            raise StorageError("Invalid object name.")

    @property
    def path(self) -> str:
        return f"{self.tenant_id}/{self.root_family_id}/{self.name}"


@dataclass(frozen=True)
class ObjectInfo:
    uri: str
    length: int
    sha256: str
    content_type: str
    created_at: datetime
    version: str

    def verify(self, data: bytes) -> None:
        if self.length != len(data) or self.sha256 != sha256(data).hexdigest():
            raise StorageError("Stored object integrity check failed.")


class ObjectStore(Protocol):
    def put_bytes(
        self, key: ObjectKey, data: bytes, content_type: str
    ) -> ObjectInfo: ...
    def get_bytes(self, key: ObjectKey) -> bytes: ...
    def head(self, key: ObjectKey) -> ObjectInfo: ...
    def exists(self, key: ObjectKey) -> bool: ...
    def delete(self, key: ObjectKey) -> None: ...


def require_scope(tenant_id: UUID, key: ObjectKey) -> None:
    if key.tenant_id != tenant_id:
        raise StorageError("Object is outside the tenant scope.")
