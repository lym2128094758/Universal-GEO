"""Durable publication of immutable article originals in each local project."""

import os
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile

from geo.studio.dr2 import fingerprint, require, safe, under


def validate(path: Path, expected: str, size: int):
    require(
        safe(path).is_file()
        and path.stat().st_size == size
        and fingerprint(path) == expected,
        "导入原件摘要不符，已保留现有文件。请先核对原件和备份。",
    )


def publish(temp, final):
    # No replace semantics: another importer may have published the same digest.
    if os.name == "nt":
        os.rename(temp, final)
    else:
        os.link(temp, final)


def persist(root: Path, space: str, raw: bytes, expected: str):
    require(sha256(raw).hexdigest() == expected, "输入摘要与导入记录不符")
    folder = sha256(space.encode()).hexdigest()
    final = under(root, f"objects/{folder}/{expected}")
    if final.exists():
        validate(final, expected, len(raw))
        return final
    staging = under(root, "incoming")
    staging.mkdir(parents=True, exist_ok=True)
    final.parent.mkdir(parents=True, exist_ok=True)
    # Keep incomplete bytes outside objects/ and runs/ so backups cannot see them.
    temp = None
    try:
        with NamedTemporaryFile(
            dir=staging, prefix="article-", suffix=".part", delete=False
        ) as f:
            temp = Path(f.name)
            f.write(raw)
            f.flush()
            os.fsync(f.fileno())
        validate(temp, expected, len(raw))
        try:
            publish(temp, final)
        except FileExistsError:
            pass
        validate(final, expected, len(raw))
        return final
    finally:
        if temp is not None:
            temp.unlink(missing_ok=True)
