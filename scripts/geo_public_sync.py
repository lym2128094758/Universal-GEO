"""Build one public review snapshot from an exact, version-bound allowlist."""

import json
import os
import re
import subprocess
from hashlib import sha256
from pathlib import PurePosixPath

if __package__:
    from .geo_sync_audit import (
        CAPTURES,
        NEUTRAL_EMAIL,
        excluded_path,
        git,
        inspect_text,
        protected_sentences,
        reviewed_capture,
    )
else:
    from geo_sync_audit import (
        CAPTURES,
        NEUTRAL_EMAIL,
        excluded_path,
        git,
        inspect_text,
        protected_sentences,
        reviewed_capture,
    )

from detect_secrets.settings import default_settings

FORMAT = "geo-public-research-v1"
SHA = re.compile(r"[0-9a-f]{40}")
DIGEST = re.compile(r"[0-9a-f]{64}")
PUBLIC_TOP_LEVEL = frozenset(
    {
        "DESIGNER_START_HERE.md",
        "SYSTEM_ARCHITECTURE.md",
        "MODULE_STATUS.md",
        "ARTICLE_OPTIMIZATION_STATUS.md",
        "SAFETY_STATUS.md",
        "RESEARCH_INDEX.md",
        "OPEN_PROBLEMS.md",
        "CURRENT_DECISIONS.md",
        "NEXT_WORK_PACKAGE.md",
        "REPRODUCE.md",
        "PUBLICATION_MANIFEST.md",
        "MASTER_REPORT.md",
        "DEVELOPMENT_PROGRESS.md",
        "EXPERIMENT_STATUS.md",
        "STRATEGY_STATUS.md",
        "CORE_DEVELOPMENT_QUEUE.md",
        "CORE_DEVELOPMENT_QUEUE.json",
        "ACTIVE_WORK_PACKAGE.md",
        "RESUME_PROMPT.md",
        "AGENTS.md",
    }
)
PUBLIC_AREAS = {
    "src/geo/": {".py"},
    "tests/": {".py"},
    "scripts/": {".py"},
    "docs/": {".md"},
    "research/review/": {".csv", ".json"},
    "research/designer-review/": {".json"},
    "research/results/": {".json", ".csv"},
    "research/": {".md"},
}


def safe_path(value):
    if not isinstance(value, str) or not re.fullmatch(
        r"[a-zA-Z0-9][a-zA-Z0-9_./-]*", value
    ):
        return False
    path = PurePosixPath(value)
    protected_areas = {"raw", "private", "customer", "internal", "receipts"}
    if (
        str(path) != value
        or ".." in path.parts
        or excluded_path(value)
        or protected_areas.intersection(part.casefold() for part in path.parts)
    ):
        return False
    return (
        value in PUBLIC_TOP_LEVEL
        or value in CAPTURES
        or value
        in {
            "src/geo/studio/web/deep3.js",
            "src/geo/studio/web/bt5.js",
            "research/RESEARCH_VERSION_MATRIX.csv",
            "research/EXPERIMENT_REGISTRY.csv",
        }
        or any(
            value.startswith(prefix) and path.suffix in endings
            for prefix, endings in PUBLIC_AREAS.items()
        )
    )


def load_manifest(path):
    def unique(pairs):
        data = dict(pairs)
        if len(data) != len(pairs):
            raise ValueError("公开白名单含重复键")
        return data

    payload = json.loads(path.read_text(encoding="utf-8-sig"), object_pairs_hook=unique)
    if (
        not isinstance(payload, dict)
        or set(payload) != {"version", "remote_base", "local_revision", "files"}
        or payload["version"] != FORMAT
        or not all(
            isinstance(payload[k], str) and SHA.fullmatch(payload[k])
            for k in ("remote_base", "local_revision")
        )
        or not isinstance(payload["files"], dict)
        or not payload["files"]
        or any(
            not safe_path(name)
            or not isinstance(digest, str)
            or not DIGEST.fullmatch(digest)
            for name, digest in payload["files"].items()
        )
        or len(payload["files"]) != len({path.casefold() for path in payload["files"]})
    ):
        raise ValueError("无效公开白名单或路径边界")
    return payload


def reviewed_blobs(source, manifest, confidential):
    revision = manifest["local_revision"]
    markers = protected_sentences(confidential)
    personal_emails = {
        value.lower()
        for value in git(source, "log", "--format=%ae%n%ce", revision).splitlines()
        if b"@" in value
        and not value.lower().endswith(
            (b".invalid", b".local", b"@users.noreply.github.com")
        )
    }
    allowed = {}
    with default_settings():
        for name, digest in sorted(manifest["files"].items()):
            metadata = git(source, "ls-tree", "-z", revision, "--", name)
            expected_name = b"\t" + name.encode() + b"\0"
            if not metadata.startswith(
                (b"100644 blob ", b"100755 blob ")
            ) or not metadata.endswith(expected_name):
                raise ValueError("公开白名单存在未登记或非普通文件")
            raw = git(source, "show", f"{revision}:{name}")
            if sha256(raw).hexdigest() != digest:
                raise ValueError("公开白名单校验值与本地文件不一致")
            if name in CAPTURES:
                if not reviewed_capture(name, raw):
                    raise ValueError("未经核验的截图")
                allowed[name] = (metadata[:6], raw)
                continue
            try:
                content = raw.decode("utf-8-sig")
            except UnicodeDecodeError:
                raise ValueError("禁止发布未知二进制内容") from None
            if (
                any(fragment in content for fragment in markers)
                or any(address in raw.lower() for address in personal_emails)
                or inspect_text(name, content)[0]
            ):
                raise ValueError("公开白名单文件仍含敏感匹配")
            allowed[name] = (metadata[:6], raw)
    return allowed


def stage(target, base, files):
    """Use only the already public base and vetted additions. No source Git ancestry."""
    env = os.environ | {
        "GIT_AUTHOR_NAME": "Universal GEO",
        "GIT_COMMITTER_NAME": "Universal GEO",
        "GIT_AUTHOR_EMAIL": NEUTRAL_EMAIL,
        "GIT_COMMITTER_EMAIL": NEUTRAL_EMAIL,
    }

    def write_git(*args, data=None):
        return subprocess.run(
            ["git", "-C", str(target), *args],
            input=data,
            env=env,
            check=True,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        ).stdout.strip()

    write_git("read-tree", base)
    for name, (mode, raw) in files.items():
        blob = write_git("hash-object", "-w", "--stdin", data=raw).decode()
        write_git(
            "update-index", "--add", "--cacheinfo", f"{mode.decode()},{blob},{name}"
        )
    tree = write_git("write-tree").decode()
    if tree.encode() == git(target, "rev-parse", f"{base}^{{tree}}").strip():
        return base, []
    changed = git(target, "diff-tree", "-r", "-z", "--name-only", base, tree)
    paths = [name.decode() for name in changed.split(b"\0") if name]
    if not paths or not set(paths) <= files.keys():
        raise ValueError("公开预览的路径超出审核范围")
    planned = write_git(
        "commit-tree",
        tree,
        "-p",
        base,
        "-m",
        "Publish reviewed Universal GEO research snapshot",
    ).decode()
    for name in paths:
        if git(target, "show", f"{planned}:{name}") != files[name][1]:
            raise ValueError("公开提交和审核文本不一致")
    write_git("update-ref", "refs/heads/public-reviewed", planned)
    return planned, paths
