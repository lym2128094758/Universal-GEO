"""Filesystem backend with atomic publication of an object and its metadata."""

import json
import os
from dataclasses import asdict
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path, PurePath, PureWindowsPath
from shutil import rmtree
from tempfile import TemporaryDirectory
from uuid import UUID

from geo.infrastructure.storage.object_store import (
    ObjectInfo,
    ObjectKey,
    StorageError,
    require_scope,
)


def same_location(path: PurePath, resolved: PurePath) -> bool:
    """Windows can retain its extended drive prefix during concurrent mkdir."""
    if path == resolved:
        return True
    if not isinstance(path, PureWindowsPath) or not isinstance(
        resolved, PureWindowsPath
    ):
        return False
    if not path.is_absolute() or len(path.drive) != 2 or path.drive[1] != ":":
        return False
    return resolved == PureWindowsPath("\\\\?\\" + str(path))


class LocalStore:
    def __init__(self, root: Path, tenant_id: UUID) -> None:
        self.root = root.resolve()
        self.tenant_id = tenant_id

    def _path(self, key: ObjectKey) -> Path:
        require_scope(self.tenant_id, key)
        path = self.root.joinpath(*key.path.split("/"))
        if not same_location(path, path.resolve()) or any(
            part.is_symlink() or part.is_junction()
            for part in (
                path.parent.parent,
                path.parent,
                path,
                path / "payload",
                path / "metadata.json",
            )
        ):
            raise StorageError("Unsafe object path.")
        return path

    def _read(self, key: ObjectKey) -> tuple[ObjectInfo, bytes]:
        path = self._path(key)
        try:
            fields = json.loads((path / "metadata.json").read_text(encoding="utf-8"))
            fields["created_at"] = datetime.fromisoformat(fields["created_at"])
            info = ObjectInfo(**fields)
            if info.uri != f"geo-local://{key.path}" or info.version != info.sha256:
                raise StorageError("Stored object identity does not match its path.")
            data = (path / "payload").read_bytes()
            info.verify(data)
        except (OSError, ValueError, TypeError, KeyError) as exc:
            raise StorageError("Local object could not be read.") from exc
        return info, data

    def put_bytes(self, key: ObjectKey, data: bytes, content_type: str) -> ObjectInfo:
        path = self._path(key)
        digest = sha256(data).hexdigest()
        info = ObjectInfo(
            f"geo-local://{key.path}",
            len(data),
            digest,
            content_type,
            datetime.now(UTC),
            digest,
        )
        try:
            path.parent.mkdir(parents=True, exist_ok=True)
            if not path.exists():
                with TemporaryDirectory(dir=self.root) as folder:
                    staging = Path(folder) / "object"
                    staging.mkdir()
                    with (staging / "payload").open("wb") as file:
                        file.write(data)
                        file.flush()
                        os.fsync(file.fileno())
                    info.verify((staging / "payload").read_bytes())
                    with (staging / "metadata.json").open(
                        "w", encoding="utf-8"
                    ) as file:
                        json.dump(
                            {**asdict(info), "created_at": info.created_at.isoformat()},
                            file,
                        )
                        file.flush()
                        os.fsync(file.fileno())
                    try:
                        staging.rename(path)
                    except OSError:
                        if not path.is_dir():
                            raise
            stored, actual = self._read(key)
        except OSError as exc:
            raise StorageError("Local object could not be written.") from exc
        if actual != data or stored.content_type != content_type:
            raise StorageError("Immutable object already contains different data.")
        return stored

    def get_bytes(self, key: ObjectKey) -> bytes:
        return self._read(key)[1]

    def head(self, key: ObjectKey) -> ObjectInfo:
        return self._read(key)[0]

    def exists(self, key: ObjectKey) -> bool:
        if not self._path(key).exists():
            return False
        self.head(key)
        return True

    def delete(self, key: ObjectKey) -> None:
        path = self._path(key)
        try:
            rmtree(path)
        except FileNotFoundError:
            return
        except OSError as exc:
            raise StorageError("Local object could not be deleted.") from exc
