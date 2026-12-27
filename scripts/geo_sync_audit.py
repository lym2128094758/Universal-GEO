"""Read-only inspection of all file versions and messages reachable from a ref."""

import re
import subprocess
import sys
from collections import Counter
from hashlib import sha256
from pathlib import Path

from detect_secrets.core.scan import _process_line_based_plugins
from detect_secrets.settings import default_settings

NEUTRAL_EMAIL = "history@universal-geo.invalid"
SYNTHETIC_REVISIONS = {
    ("scripts/run_geo_exp002_extension.py", "574e18a8156497689f151fa3c2c42cc9b2b83c8c"),
    ("scripts/run_sem002_r1.py", "a52ccb47231c13ce73a052798579df726e554654"),
}
DIGEST_FIELD = re.compile(
    r'^\s*"(?:[a-z_]+_sha256|sha256|preregistration_hash)"\s*:\s*"[a-f0-9]{64}"\s*,?\s*$'
)
HARD_MARKERS = {
    "credential-token-shape": re.compile(
        r"(?i)(?:gh[pousr]_[a-z0-9]{30,}|github_pat_[a-z0-9_]{35,}"
        r"|sk-(?:proj-|ant-)?[a-z0-9_-]{24,}|(?:AKIA|ASIA)[A-Z0-9]{16}"
        r"|xox[baprs]-[a-z0-9-]{10,}|AIza[a-z0-9_-]{30,})"
    ),
    "credential-url": re.compile(
        r"(?i)(?:https?|postgres(?:ql)?(?:\+[a-z]+)?|mongodb(?:\+srv)?|redis)"
        r"://[^/\s@<>]{1,100}:[^/\s@<>]{2,150}@"
    ),
    "private-key": re.compile(
        r"-----BEGIN (?:RSA |EC |OPENSSH |DSA )?PRIVATE KEY-----"
    ),
}
SENSITIVE_SUFFIX = {
    ".pem",
    ".key",
    ".pfx",
    ".dpapi",
    ".dump",
    ".backup",
    ".bak",
    ".sqlite",
    ".sqlite3",
    ".db",
    ".gguf",
    ".onnx",
    ".safetensors",
    ".pt",
    ".zip",
    ".7z",
    ".rar",
}
SENSITIVE_FOLDERS = {
    ".venv",
    "node_modules",
    ".cache",
    ".pytest_cache",
    ".ruff_cache",
    "__pycache__",
    "browser_data",
    "browser-profile",
    "raw-responses",
    "raw-requests",
}


# Only the two reviewed fictional Studio captures are allowed, byte for byte.
CAPTURES = {
    "research/review/article-cases/accepted.png": {
        "sha256": "81cf6f94cfda1d0116394c8a1ddbeb7316b39f52f3e48429e269decfa824fac3"
    },
    "research/review/article-cases/result.png": {
        "sha256": "2303e994a61a8993f4d0d14c6b0a021fc531e0e83e6962fa8abb73f93713312d"
    },
}


def reviewed_capture(name, raw):
    return (
        name in CAPTURES
        and raw.startswith(b"\x89PNG\r\n\x1a\n")
        and sha256(raw).hexdigest() == CAPTURES[name]["sha256"]
        and not any(rule.search(raw.decode("latin1")) for rule in HARD_MARKERS.values())
    )


def git(repo, *args, data=None):
    return subprocess.run(
        ["git", "-C", str(repo), *args],
        input=data,
        stdout=subprocess.PIPE,
        stderr=subprocess.DEVNULL,
        check=True,
    ).stdout


def excluded_path(path):
    relative = Path(path.lower().replace("\\", "/"))
    return bool(
        set(relative.parts) & SENSITIVE_FOLDERS
        or relative.suffix in SENSITIVE_SUFFIX
        or relative.name.startswith(".env")
        and relative.name != ".env.example"
        or relative.name in {"credentials.json", "local state", "login data", "cookies"}
    )


def protected_sentences(paths):
    return {
        sentence.strip()
        for path in paths
        for sentence in re.split(
            r"[。；！？\r\n]", Path(path).read_text(encoding="utf-8-sig")
        )
        if len(sentence.strip()) >= 34
    }


def checked_digest(secret, path, lines):
    line = lines[secret.line_number - 1]
    if (
        path == "scripts/geo_github_sync.py"
        and line
        == 'SLUG = "lym2128094758/Universal-GEO"'  # pragma: allowlist secret - public repository identifier
    ):
        return secret.type == "Base64 High Entropy String"
    if path == ".secrets.baseline" and re.fullmatch(
        r'\s*"hashed_secret": "[a-f0-9]{40}",?', line
    ):
        return secret.type in {"Hex High Entropy String", "Secret Keyword"}
    if secret.type != "Hex High Entropy String":
        return False
    if path == "scripts/geo_sync_audit.py" and re.fullmatch(
        r'\s*\("scripts/(?:run_geo_exp002_extension|run_sem002_r1)\.py", "[a-f0-9]{40}"\),',
        line,
    ):
        return True
    if path == "research/results/negative-prerequisite-build084.json" and re.fullmatch(
        r'\s*"source": "[a-f0-9]{64}",?', line
    ):
        return True
    if path.startswith("research/results/") and re.fullmatch(
        r'\s*"(?:body_hash|source_hash|candidate|fixed_scope|scope_id)": "[a-f0-9]{64}",?',
        line,
    ):
        return True
    if (path, secret.secret_hash) in SYNTHETIC_REVISIONS:
        return True
    return bool(DIGEST_FIELD.fullmatch(lines[secret.line_number - 1]))


def inspect_text(path, content):
    lines = content.splitlines()
    findings = [
        {"path": path, "line": number, "type": reason}
        for number, line in enumerate(lines, 1)
        for reason, needle in HARD_MARKERS.items()
        if needle.search(line)
    ]
    reviewed = 0
    if path != "uv.lock":
        for secret in _process_line_based_plugins(list(enumerate(lines, 1)), path):
            if checked_digest(secret, path, lines):
                reviewed += 1
            else:
                findings.append(
                    {"path": path, "line": secret.line_number, "type": secret.type}
                )
    return findings, reviewed


def inspect_worktree(repo, paths):
    root = repo.resolve()
    findings = []
    with default_settings():
        for path in paths:
            name = Path(path).as_posix()
            file = repo / path
            if (
                excluded_path(name)
                or file.is_symlink()
                or not file.resolve().is_relative_to(root)
            ):
                findings.append({"path": name, "type": "excluded-path"})
                continue
            try:
                raw = file.read_bytes()
                if reviewed_capture(name, raw):
                    continue
                if name in CAPTURES:
                    raise ValueError("unapproved capture")
                text = raw.decode("utf-8-sig")
            except (OSError, ValueError):
                findings.append({"path": name, "type": "unreadable-or-binary"})
                continue
            detected, _reviewed = inspect_text(name, text)
            findings.extend(detected)
    return findings


def inspect_history(repo, ref, *, private_files=()):
    markers = protected_sentences(private_files)
    commits = git(repo, "rev-list", "--count", ref).decode().strip()
    local_contacts = {
        address.lower()
        for address in git(repo, "log", "--format=%ae%n%ce", ref).splitlines()
        if b"@" in address
        and not address.lower().endswith(
            (b".local", b".invalid", b"@users.noreply.github.com")
        )
    }
    objects = git(repo, "rev-list", "--objects", ref)
    catalog = git(
        repo,
        "cat-file",
        "--batch-check=%(objecttype) %(objectname) %(objectsize) %(rest)",
        data=objects,
    )
    paths = git(
        repo, "log", ref, "--name-only", "--no-renames", "--format=", "-z"
    ).decode("utf8")
    candidates = [
        (x[0], x[1], int(x[2]), x[3].decode("utf8") if len(x) > 3 else "commit")
        for line in catalog.splitlines()
        if (x := line.split(b" ", 3))[0] in (b"blob", b"commit")
    ]
    identities = set()
    findings = [
        {"path": path, "type": "excluded-path"}
        for path in sorted(set(paths.split("\0")))
        if path and excluded_path(path)
    ]
    modes = git(repo, "log", ref, "--raw", "--no-renames", "--format=", "-z")
    if re.search(
        rb"(?:^|\x00|\n):(?:120000|160000) |:(?:\d{6}) (?:120000|160000) ", modes
    ):
        findings.append({"path": "history", "type": "symlink-or-submodule"})
    reviewed_digests = 0
    counts = Counter()
    with (
        subprocess.Popen(
            ["git", "-C", str(repo), "cat-file", "--batch"],
            stdin=subprocess.PIPE,
            stdout=subprocess.PIPE,
            stderr=subprocess.DEVNULL,
        ) as stream,
        default_settings(),
    ):
        for kind, object_id, size, path in candidates:
            stream.stdin.write(object_id + b"\n")
            stream.stdin.flush()
            header = stream.stdout.readline().split()
            if header != [object_id, kind, str(size).encode()]:
                raise ValueError("Incomplete Git object scan")
            raw = stream.stdout.read(size)
            if len(raw) != size or stream.stdout.read(1) != b"\n":
                raise ValueError("Incomplete Git object")
            counts[kind.decode()] += 1
            if reviewed_capture(path, raw):
                reviewed_digests += 1
                continue
            if path in CAPTURES:
                findings.append({"path": path, "type": "capture-drift"})
                continue
            try:
                content = raw.decode("utf-8-sig")
            except UnicodeDecodeError:
                findings.append({"path": path, "type": "binary-review"})
                continue
            if kind == b"commit":
                headers, _, content = content.partition("\n\n")
                identities.update(
                    re.findall(
                        r"^(?:author|committer) (.+) \d+ [+-]\d+$",
                        headers,
                        re.MULTILINE,
                    )
                )
            if any(address in content.lower().encode() for address in local_contacts):
                findings.append({"path": path, "type": "local-git-identity-in-content"})
            if any(fragment in content for fragment in markers):
                findings.append({"path": path, "type": "retained-private-source-match"})
            detected, reviewed = inspect_text(path, content)
            findings.extend(detected)
            reviewed_digests += reviewed
        stream.stdin.close()
    return {
        "ref": ref,
        "commit_count": int(commits),
        "objects": dict(counts),
        "known_private_sources_checked": len(private_files),
        "reviewed_digest_markers": reviewed_digests,
        "identity_projection_required": any(
            not value.endswith(f"<{NEUTRAL_EMAIL}>") for value in identities
        ),
        "findings": findings,
    }


if __name__ == "__main__":
    alerts = inspect_worktree(Path.cwd(), sys.argv[1:])
    for alert in alerts:
        print(f"{alert['path']}:{alert.get('line', 0)} {alert['type']}")
    raise SystemExit(1 if alerts else 0)
