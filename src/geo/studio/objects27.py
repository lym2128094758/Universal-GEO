"""Durable publication of immutable article originals in each local project."""

import os
import re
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


def checked_origin(root, space, origin):
    """Derive provenance from the project object. The draft may have been edited."""
    from geo.studio.article import read_document

    require(
        isinstance(origin, dict) and set(origin) == {"format", "positions", "sha256"},
        "原件信息不完整",
    )
    key = origin["sha256"]
    require(isinstance(key, str) and re.fullmatch("[0-9a-f]{64}", key), "原件编号无效")
    fmt = origin["format"]
    require(
        fmt in ("markdown", "text", "html", "pdf", "docx", "table", "snapshot", "rich"),
        "原件格式无效",
    )
    folder = sha256(space.encode()).hexdigest()
    try:
        path = under(root, f"objects/{folder}/{key}")
        require(
            path.is_file() and path.stat().st_size <= 12_000_000,
            "本项目中未找到有效原件",
        )
        raw = path.read_bytes()
    except OSError as exc:
        raise ValueError("本机原件无法读取") from exc
    require(sha256(raw).hexdigest() == key, "原件摘要不符")
    actual = read_document(raw, fmt)["origin"]
    require(actual == origin, "原件位置与导入记录不一致")
    return actual
