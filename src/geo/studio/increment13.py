"""Append-only file-level differential archives for completed Studio DR2 snapshots.

A restore needs the original full parent and one externally pinned delta digest.
No live database connection is opened and no original file is modified. PostgreSQL
table COPY streams are indivisible files. A restored folder remains a DR2 snapshot.
"""

import json
import os
import re
from hashlib import sha256
from pathlib import Path, PureWindowsPath
from tempfile import TemporaryDirectory
from uuid import uuid4

from geo.studio import dr2

VERSION = "studio-differential-1"
HEX = re.compile("[a-f0-9]{64}")
TABLE = re.compile(r"(?:geo_core|geo_studio|public)\.[a-z][a-z0-9_]*")
META = {"manifest.json", "manifest.sha256"}
INDEX = {"delta.json", "delta.sha256", "target.json"}
CHUNK = 1024 * 1024


def _require(valid, msg):
    if not valid:
        raise ValueError(msg)


def checked_root(root):
    value = Path(root)
    _require(
        ".." not in value.parts and not str(value).startswith(("//", "\\\\")),
        "目录无效",
    )
    value = value.absolute()
    # Apply Windows extended syntax only to checked local roots, never to user input.
    if os.name == "nt":
        _require(re.fullmatch(r"[A-Za-z]:", value.drive), "仅允许本机驱动器")
        value = Path("\\\\?\\" + str(value))
    for part in [*reversed(value.parents), value]:
        dr2.safe(part)
    return value


def _member(name):
    _require(
        isinstance(name, str) and name and "\\" not in name and ":" not in name,
        "清单路径非法",
    )
    for part in name.split("/"):
        _require(
            part not in ("", ".", "..")
            and not part.endswith((" ", "."))
            and not PureWindowsPath(part).is_reserved()
            and not re.search(r'[\x00-\x1f<>?"*|]', part),
            "路径穿越或非法文件名",
        )
    return name


def _files(folder):
    found = set()
    pending = [folder]
    while pending:
        directory = pending.pop()
        for entry in directory.iterdir():
            dr2.safe(entry)
            if entry.is_dir():
                pending.append(entry)
            else:
                _require(entry.is_file(), "快照包含非普通文件")
                found.add(_member(entry.relative_to(folder).as_posix()))
    return found


def _decode(raw):
    def unique(pairs):
        result = {}
        for k, v in pairs:
            _require(k not in result, "清单含重复字段")
            result[k] = v
        return result

    parsed = json.loads(raw, object_pairs_hook=unique)
    _require(isinstance(parsed, dict), "清单结构无效")
    return parsed


def _hash(value):
    _require(isinstance(value, str) and HEX.fullmatch(value), "摘要格式无效")
    return value


def _layout(raw, identifier):
    m = _decode(raw)
    _require(
        m.get("database") == dr2.DB
        and isinstance(identifier, str)
        and dr2.ID.fullmatch(identifier)
        and m.get("id") == identifier,
        "快照身份不符",
    )
    data = m.get("data")
    metadata = m.get("metadata")
    files = m.get("files")
    _require(
        isinstance(data, dict)
        and data
        and isinstance(metadata, dict)
        and isinstance(metadata.get("tables"), dict)
        and set(data) == set(metadata["tables"])
        and isinstance(metadata.get("version"), str)
        and re.fullmatch(r"[A-Za-z0-9_]+", metadata["version"])
        and isinstance(m.get("sequences"), dict)
        and isinstance(files, dict),
        "快照结构或迁移版本有误",
    )
    members = {}
    for name, stat in data.items():
        _require(
            TABLE.fullmatch(name)
            and isinstance(stat, dict)
            and type(stat.get("rows")) is int
            and stat["rows"] >= 0,
            "表名或行数无效",
        )
        members[f"database/{name}.copy"] = (_hash(stat.get("sha256")), stat["rows"])
    for name, checksum in files.items():
        _member(name)
        _require(name.startswith(("objects/", "runs/", "configs/")), "非 DR2 对象")
        if name.startswith("objects/"):
            _require(name.rsplit("/", 1)[-1] == checksum, "对象标识与摘要不一致")
        members[name] = (_hash(checksum), None)
    # Reject aliasing even on a case-sensitive source filesystem.
    names = set()
    dirs = set()
    for name in members:
        parts = name.casefold().split("/")
        key = "/".join(parts)
        prefixes = {"/".join(parts[:i]) for i in range(1, len(parts))}
        _require(
            key not in names and key not in dirs and not prefixes & names, "路径冲突"
        )
        names.add(key)
        dirs.update(prefixes)
    return members


def _read(folder, name):
    path = dr2.under(folder, name)
    _require(path.is_file(), "缺少清单文件")
    return path.read_bytes()


def _copy_checked(folder, name, expected, to=None):
    path = dr2.under(folder, name)
    _require(path.is_file(), "快照成员缺失")
    digest = sha256()
    size = rows = 0
    with path.open("rb") as source:
        if to is not None:
            target = dr2.under(to, name)
            target.parent.mkdir(parents=True, exist_ok=True)
            dest = target.open("xb")
        else:
            dest = None
        try:
            while block := source.read(CHUNK):
                size += len(block)
                digest.update(block)
                if expected[1] is not None:
                    rows += block.count(b"\n")
                if dest:
                    dest.write(block)
        finally:
            if dest:
                dest.close()
    _require(
        digest.hexdigest() == expected[0]
        and (expected[1] is None or rows == expected[1]),
        "快照成员摘要或行数不符",
    )
    return size


def _full(folder):
    _require(
        folder.is_dir() and dr2.ID.fullmatch(folder.name), "缺少完整父本或目标快照"
    )
    raw = _read(folder, "manifest.json")
    pin = sha256(raw).hexdigest()
    _require(
        _read(folder, "manifest.sha256").decode("ascii").strip() == pin, "全量清单损坏"
    )
    members = _layout(raw, folder.name)
    _require(_files(folder) == set(members) | META, "全量成员缺失或未登记")
    sizes = {name: _copy_checked(folder, name, spec) for name, spec in members.items()}
    return raw, pin, members, sizes


def _diff(parent, target):
    changed = sorted(k for k, v in target.items() if parent.get(k) != v)
    removed = sorted(set(parent) - set(target))
    return changed, removed


def _destination(output_root, identifier, inputs):
    root = checked_root(output_root)
    dest = dr2.under(root, identifier)
    _require(not any(root.is_relative_to(src) for src in inputs), "输出不可嵌套到输入")
    _require(not dest.exists(), "目标已存在，禁止覆盖")
    root.mkdir(parents=True, exist_ok=True)
    return root, dest


def _write(path, raw):
    with path.open("xb") as stream:
        stream.write(raw)


def _publish(staged, dest):
    _require(not dr2.safe(dest).exists(), "目标已存在，禁止覆盖")
    staged.rename(dest)


def _inspect(parent, folder, expected_sha256):
    _require(folder.is_dir() and dr2.ID.fullmatch(folder.name), "找不到差异备份")
    pin = _hash(expected_sha256)
    raw = _read(folder, "delta.json")
    _require(
        sha256(raw).hexdigest() == pin
        and _read(folder, "delta.sha256").decode("ascii").strip() == pin,
        "差异清单校验失败",
    )
    m = _decode(raw)
    _require(
        m.get("version") == VERSION
        and m.get("id") == folder.name
        and m.get("parent_id") == parent.name,
        "差异父本身份不符",
    )
    _, source_pin, before, before_sizes = _full(parent)
    _require(source_pin == m.get("parent_sha256"), "差异父本摘要不符")
    target_raw = _read(folder, "target.json")
    _require(
        sha256(target_raw).hexdigest() == m.get("target_sha256")
        and m.get("target_id") != m.get("parent_id"),
        "目标清单不符",
    )
    after = _layout(target_raw, m.get("target_id"))
    changed, removed = _diff(before, after)
    _require(
        m.get("changed") == changed and m.get("removed") == removed, "差异集合不一致"
    )
    _require(
        _files(folder) == INDEX | {"payload/" + n for n in changed},
        "差异成员缺失或未登记",
    )
    sizes = {n: _copy_checked(folder, "payload/" + n, after[n]) for n in changed}
    full_bytes = sum(sizes[n] if n in sizes else before_sizes[n] for n in after)
    report = {
        "id": folder.name,
        "parent_id": parent.name,
        "target_id": m["target_id"],
        "sha256": pin,
        "target_sha256": m["target_sha256"],
        "parent_sha256": source_pin,
        "changed": len(changed),
        "removed": len(removed),
        "reused": len(after) - len(changed),
        "copied_bytes": sum(sizes.values()),
        "full_bytes": full_bytes,
        "verified": "MATCH",
        "database_restored": False,
    }
    return report, after, set(changed), target_raw


def create_delta(parent, current, output_root):
    """Compare two verified full snapshots, then publish a new delta directory."""
    parent, current = map(checked_root, (parent, current))
    _require(parent.name != current.name, "父本与目标相同")
    _, source_pin, before, _ = _full(parent)
    target_raw, target_pin, after, _ = _full(current)
    key = uuid4().hex
    root, dest = _destination(output_root, key, (parent, current))
    changed, removed = _diff(before, after)
    m = {
        "version": VERSION,
        "id": key,
        "parent_id": parent.name,
        "parent_sha256": source_pin,
        "target_id": current.name,
        "target_sha256": target_pin,
        "changed": changed,
        "removed": removed,
    }
    raw = json.dumps(
        m, sort_keys=True, ensure_ascii=False, separators=(",", ":"), allow_nan=False
    ).encode()
    pin = sha256(raw).hexdigest()
    with TemporaryDirectory(dir=root, prefix=".pending-") as tmp:
        staged = Path(tmp) / key
        staged.mkdir()
        for name in changed:
            _copy_checked(current, name, after[name], staged / "payload")
        _write(staged / "target.json", target_raw)
        _write(staged / "delta.json", raw)
        _write(staged / "delta.sha256", pin.encode("ascii"))
        result, *_ = _inspect(parent, staged, pin)
        _publish(staged, dest)
    return result


def verify_delta(parent, delta, *, expected_sha256):
    """Require the caller's independent pin, not just the checksum beside the archive."""
    result, *_ = _inspect(checked_root(parent), checked_root(delta), expected_sha256)
    return result


def restore_delta(parent, delta, output_root, *, expected_sha256):
    """Materialize a complete snapshot into a new directory, without starting DR2."""
    parent, delta = map(checked_root, (parent, delta))
    report, after, changed, manifest = _inspect(parent, delta, expected_sha256)
    root, dest = _destination(output_root, report["target_id"], (parent, delta))
    with TemporaryDirectory(dir=root, prefix=".pending-") as tmp:
        staged = Path(tmp) / dest.name
        staged.mkdir()
        for name, spec in after.items():
            _copy_checked(
                delta / "payload" if name in changed else parent, name, spec, staged
            )
        _write(staged / "manifest.json", manifest)
        _write(staged / "manifest.sha256", report["target_sha256"].encode("ascii"))
        _, pin, _, _ = _full(staged)
        _require(pin == report["target_sha256"], "还原清单不符")
        dr2.inspect_manifest(staged)
        _publish(staged, dest)
    return {**report, "materialized": True}
