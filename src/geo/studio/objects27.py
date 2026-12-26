"""Durable publication of immutable article originals in each local project."""

import json
import os
import re
import stat
from collections import OrderedDict
from hashlib import sha256
from pathlib import Path
from tempfile import NamedTemporaryFile
from threading import Lock
from time import time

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


STAGING_REVIEW_AGE = 24 * 60 * 60
STAGING_NAME = re.compile(r"article-[a-zA-Z0-9_]+\.part")


def staging_status(root: Path, *, now=None):
    """Count probable import temporaries without opening, moving or deleting them."""
    current_time = time() if now is None else now
    counters = {
        "files": 0,
        "bytes": 0,
        "review_files": 0,
        "review_bytes": 0,
        "age_seconds": STAGING_REVIEW_AGE,
        "skipped": 0,
        "evidence": "LOCAL_METADATA",
    }
    try:
        folder = under(root, "incoming")
        with os.scandir(folder) as entries:
            for entry in entries:
                if not STAGING_NAME.fullmatch(entry.name):
                    continue
                try:
                    info = entry.stat(follow_symlinks=False)
                except FileNotFoundError:
                    # Successful import may publish while staging is inspected.
                    continue
                except OSError:
                    counters["skipped"] += 1
                    continue
                if not stat.S_ISREG(info.st_mode) or (
                    getattr(info, "st_file_attributes", 0)
                    & stat.FILE_ATTRIBUTE_REPARSE_POINT
                ):
                    counters["skipped"] += 1
                    continue
                counters["files"] += 1
                counters["bytes"] += info.st_size
                if current_time - info.st_mtime >= STAGING_REVIEW_AGE:
                    counters["review_files"] += 1
                    counters["review_bytes"] += info.st_size
    except FileNotFoundError:
        return {"status": "OK", **counters}
    except (OSError, ValueError):
        return {"status": "UNAVAILABLE"}
    return {"status": "OK", **counters}


# Only verified digests are retained, never uploaded bytes, names or draft text.
_ORIGINS = OrderedDict()
_ORIGIN_LOCK = Lock()
_MAX_ORIGINS = 256


def _stamp(origin):
    data = json.dumps(
        origin,
        sort_keys=True,
        ensure_ascii=False,
        allow_nan=False,
        separators=(",", ":"),
    ).encode()
    return sha256(data).digest()


def _matches_bytes(stream, size, expected):
    """Read the recorded size in bounded chunks and reject short or growing objects."""
    digest = sha256()
    buffer = memoryview(bytearray(min(size, 256 * 1024)))
    remaining = size
    while remaining:
        count = stream.readinto(buffer[:remaining])
        if not count:
            return False
        digest.update(buffer[:count])
        remaining -= count
    return not stream.read(1) and digest.hexdigest() == expected


def checked_origin(root, space, origin):
    """Derive provenance from the project object. The draft may have been edited."""
    from geo.studio.article import MAX_ARTICLE_IMPORT_BYTES, read_document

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
        require(path.is_file(), "本项目中未找到有效原件")
        size = path.stat().st_size
        require(size <= MAX_ARTICLE_IMPORT_BYTES, "本项目中未找到有效原件")
        cache_key = (sha256(os.fsencode(path.resolve())).digest(), fmt, key)
        supplied = _stamp(origin)
        with _ORIGIN_LOCK:
            cached = _ORIGINS.get(cache_key)
        with path.open("rb") as stream:
            if cached is None:
                raw = stream.read(size + 1)
                valid = len(raw) == size and sha256(raw).hexdigest() == key
            else:
                valid = _matches_bytes(stream, size, key)
    except OSError as exc:
        raise ValueError("本机原件无法读取") from exc
    require(valid, "原件摘要不符")
    if cached is not None:
        require(supplied == cached, "原件位置与导入记录不一致")
        with _ORIGIN_LOCK:
            if _ORIGINS.get(cache_key) == cached:
                _ORIGINS.move_to_end(cache_key)
        return origin
    actual = read_document(raw, fmt)["origin"]
    expected = _stamp(actual)
    require(expected == supplied, "原件位置与导入记录不一致")
    with _ORIGIN_LOCK:
        _ORIGINS[cache_key] = expected
        _ORIGINS.move_to_end(cache_key)
        if len(_ORIGINS) > _MAX_ORIGINS:
            _ORIGINS.popitem(last=False)
    return actual
