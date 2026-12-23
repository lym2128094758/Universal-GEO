"""Archive GEO desktop deliveries locally. Default invocation is read-only."""

import argparse
import json
import os
import re
import shutil
import subprocess
import uuid
from datetime import UTC, datetime
from hashlib import file_digest
from pathlib import Path
from zipfile import BadZipFile, ZipFile

CATEGORIES = (
    "01_历史工程交接包",
    "02_历史验收报告",
    "03_研究成果与修订",
    "04_独立审查与复现程序",
    "05_实验数据与结果",
    "06_阶段里程碑",
    "07_项目进度与决策记录",
    "08_归档索引与校验记录",
)
STANDARD = (
    "GEO_01_最新工程审查包.zip",
    "GEO_02_最新工程总报告.md",
    "GEO_03_最新研究成果.zip",
    "GEO_04_当前复现与修复任务.zip",
    "GEO_05_项目进度总览.md",
)
GEO = re.compile(r"^(?:Universal[_ -]GEO|GEO[-_ ]|通用\s*GEO)", re.IGNORECASE)
ARCHIVABLE = {".zip", ".md", ".pdf", ".docx", ".csv", ".json", ".jsonl", ".txt"}
REPARSE = 0x400


def desktop_path() -> Path:
    output = subprocess.check_output(
        [
            "powershell.exe",
            "-NoProfile",
            "-Command",
            "[Console]::OutputEncoding=[Text.Encoding]::UTF8; [Environment]::GetFolderPath('DesktopDirectory')",
        ]
    )
    return Path(output.decode("utf-8-sig").strip())


def reparse(path: Path) -> bool:
    return path.is_symlink() or bool(
        getattr(path.lstat(), "st_file_attributes", 0) & REPARSE
    )


def fingerprint(path: Path) -> str:
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def check(path: Path, checksum: str, suffix: str) -> None:
    if fingerprint(path) != checksum:
        raise ValueError(f"SHA256 mismatch: {path}")
    if suffix == ".zip":
        with ZipFile(path) as package:
            if package.testzip() is not None:
                raise ValueError(f"ZIP check failed: {path}")


def classify(name: str) -> int | None:
    if name in STANDARD:
        return (0, 1, 2, 3, 6)[STANDARD.index(name)]
    if not GEO.match(name):
        return None
    low = name.lower()
    if re.search(r"repro|独立审查|复现程序", low) or "复现与融合审计" in name:
        return 3
    if re.search(r"交接|review.bundle|脱敏源码|审查包|实验基础设施修订版", low, re.IGNORECASE):
        return 0
    if re.search(r"验收|总报告|测试报告", low):
        return 1
    if re.search(r"实验数据|实验结果|排序轨迹", low):
        return 4
    if re.search(r"进度|决策记录", low):
        return 6
    if re.search(r"里程碑", low):
        return 5
    if re.search(r"研究|阶段|手册|技术基线", low):
        return 2
    return None


def _write(path: Path, value: str) -> None:
    temporary = path.parent / f".geo-{uuid.uuid4().hex}.part"
    try:
        temporary.write_text(value, encoding="utf-8")
        os.replace(temporary, path)
    finally:
        temporary.unlink(missing_ok=True)


def _copy(source: Path, target: Path, digest: str, *, replace: bool = False) -> None:
    target.parent.mkdir(parents=True, exist_ok=True)
    temporary = target.parent / f".geo-{uuid.uuid4().hex}.part"
    try:
        shutil.copy2(source, temporary)
        check(temporary, digest, target.suffix.lower())
        if replace:
            os.replace(temporary, target)
        elif os.name == "nt":
            temporary.rename(target)
        else:
            os.link(temporary, target)
        check(target, digest, target.suffix.lower())
    finally:
        temporary.unlink(missing_ok=True)


def archive(
    desktop: Path,
    root: Path,
    *,
    apply: bool,
    updates: dict[str, Path],
    protect: set[str],
    release: str | None,
) -> dict:
    if (
        not desktop.is_dir()
        or any(p.is_symlink() for p in (desktop, root))
        or desktop.resolve().is_relative_to(root.resolve())
        or root.resolve().is_relative_to(desktop.resolve())
    ):
        raise ValueError(
            "Archive and desktop must be separate, non-symlinked directories."
        )
    if release and not re.fullmatch(r"[A-Za-z0-9_-]+", release):
        raise ValueError("Invalid release ID.")
    if any(name not in STANDARD for name in updates):
        raise ValueError("Only standard delivery names can be updated.")
    if any(
        source.resolve().is_relative_to(desktop.resolve())
        for source in updates.values()
    ):
        raise ValueError("Publish from the preserved engineering output directory.")
    for name, source in updates.items():
        check(source, fingerprint(source), Path(name).suffix.lower())
    stats = {
        "desktop": str(desktop),
        "archive": str(root),
        "applied": apply,
        "archived": 0,
        "duplicates": 0,
        "removed": 0,
        "released_bytes": 0,
        "actions": [],
        "pending": [],
    }
    index = root / CATEGORIES[7]
    if any(
        p.exists() and reparse(p) for p in (root, *(root / name for name in CATEGORIES))
    ):
        raise ValueError("Archive paths must be ordinary directories.")
    names_path = index / "desktop-current.json"
    current = json.loads(names_path.read_text("utf8")) if names_path.is_file() else {}
    entries = index / "archive-versions.jsonl"
    by_hash = {}
    for folder in CATEGORIES[:7]:
        for path in (root / folder).glob("**/*"):
            if (
                path.is_file()
                and not any(
                    reparse(p) for p in (path, *path.parents) if p != root.parent
                )
                and path.suffix.lower() in ARCHIVABLE
            ):
                by_hash.setdefault(fingerprint(path), path)
    for path in sorted(desktop.iterdir(), key=lambda item: item.name.casefold()):
        name = path.name
        category = classify(name)
        if (
            category is None
            or path.suffix.lower() not in ARCHIVABLE
            or not path.is_file()
            or reparse(path)
        ):
            if re.search(r"(?:^|[^a-z])geo(?:[^a-z]|$)|^wp\d+", name, re.IGNORECASE):
                stats["pending"].append(name)
            continue
        if name in protect or (name in STANDARD and name not in updates):
            continue
        replacing = name in updates
        if replacing and fingerprint(path) == fingerprint(updates[name]):
            continue
        try:
            digest = fingerprint(path)
            check(path, digest, path.suffix.lower())
            duplicate = digest in by_hash
            relative = Path(CATEGORIES[category]) / name
            if (
                replacing
                and (known := current.get(name))
                and re.fullmatch(r"[A-Za-z0-9_-]+", known)
            ):
                relative = Path(CATEGORIES[category]) / known / name
            target = by_hash.get(digest, root / relative)
            if not duplicate and target.exists():
                target = target.with_name(
                    f"{target.stem}__{digest[:12]}{target.suffix}"
                )
            if not target.resolve().is_relative_to(root.resolve()):
                raise ValueError("Destination outside archive.")
            size = path.stat().st_size
            if apply:
                if target.exists():
                    check(target, digest, path.suffix.lower())
                else:
                    _copy(path, target, digest)
                by_hash[digest] = target
                index.mkdir(parents=True, exist_ok=True)
                with entries.open("a", encoding="utf-8") as log:
                    log.write(
                        json.dumps(
                            {
                                "name": name,
                                "archive_path": target.relative_to(root).as_posix(),
                                "sha256": digest,
                                "bytes": size,
                                "mtime": path.stat().st_mtime,
                                "archived_at": datetime.now(UTC).isoformat(),
                            },
                            ensure_ascii=False,
                        )
                        + "\n"
                    )
                    log.flush()
                    os.fsync(log.fileno())
                if replacing:
                    _copy(updates[name], path, fingerprint(updates[name]), replace=True)
                else:
                    check(path, digest, path.suffix.lower())
                    path.unlink()
                    stats["removed"] += 1
                    stats["released_bytes"] += size
            stats["duplicates" if duplicate else "archived"] += 1
            stats["actions"].append(
                {
                    "file": name,
                    "archive_path": str(target),
                    "sha256": digest,
                    "status": "DUPLICATE" if duplicate else "ARCHIVE",
                    "bytes": size,
                }
            )
        except (OSError, ValueError, BadZipFile, RuntimeError) as exc:
            stats["actions"].append(
                {"file": name, "status": "ERROR", "reason": str(exc)}
            )
    for name, source in updates.items():
        destination = desktop / name
        if destination.exists():
            if reparse(destination) or fingerprint(destination) != fingerprint(source):
                continue
        elif apply:
            _copy(source, destination, fingerprint(source))
        if apply and release:
            current[name] = release
    stats["standard_files_present"] = [
        name for name in STANDARD if (desktop / name).is_file()
    ]
    if apply:
        for name in CATEGORIES:
            (root / name).mkdir(parents=True, exist_ok=True)
        _write(names_path, json.dumps(current, ensure_ascii=False, indent=2))
        _write(
            index / "待确认.md",
            "# 待确认桌面文件\n\n"
            + "".join(f"- {name}\n" for name in stats["pending"]),
        )
        _write(
            index / "最新归档总结.json", json.dumps(stats, ensure_ascii=False, indent=2)
        )
        _write(
            index / f"运行日志_{datetime.now(UTC):%Y%m%dT%H%M%S%fZ}.json",
            json.dumps(stats, ensure_ascii=False, indent=2),
        )
    return stats


def main() -> None:
    command = argparse.ArgumentParser(description=__doc__)
    command.add_argument("--desktop", type=Path)
    command.add_argument("--archive", default=Path("E:/GEO_Archive"), type=Path)
    command.add_argument("--apply", action="store_true")
    command.add_argument("--protect", action="append", default=[])
    command.add_argument("--release")
    for label in ("bundle", "report", "research", "repro", "progress"):
        command.add_argument(f"--{label}", type=Path)
    args = command.parse_args()
    updates = {
        name: src
        for name, src in zip(
            STANDARD,
            (args.bundle, args.report, args.research, args.repro, args.progress),
            strict=True,
        )
        if src is not None
    }
    result = archive(
        args.desktop or desktop_path(),
        args.archive,
        apply=args.apply,
        updates=updates,
        protect=set(args.protect),
        release=args.release,
    )
    print(json.dumps(result, ensure_ascii=False, indent=2))
    if any(x["status"] == "ERROR" for x in result["actions"]):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
