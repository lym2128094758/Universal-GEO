"""Local-only tests of the Git history projection and outbound audit."""

import subprocess

from scripts.geo_github_sync import project_history
from scripts.geo_sync_audit import NEUTRAL_EMAIL, git, inspect_history


def repository(path):
    path.mkdir()
    subprocess.run(["git", "init", "--initial-branch=main", str(path)], check=True)
    git(path, "config", "user.name", "Synthetic Local Author")
    git(path, "config", "user.email", "developer@example.invalid")
    return path


def commit(path, message):
    git(path, "add", "--all")
    git(path, "commit", "-m", message)
    return git(path, "rev-parse", "HEAD").decode().strip()


def test_detached_projection_preserves_commit_graph_and_file_bytes(tmp_path):
    repo = repository(tmp_path / "local")
    page = repo / "example.md"
    page.write_bytes(b"author Example in blob data <someone@example.invalid> 0 +0000\n")
    first = commit(repo, "historical baseline")
    page.write_bytes(page.read_bytes() + b"second version\n")
    second = commit(repo, "versioned change")
    mirror = tmp_path / "sanitized.git"
    projected = project_history(repo, mirror, second)
    assert projected != second
    assert git(repo, "rev-list", "--count", second) == git(
        mirror, "rev-list", "--count", projected
    )
    assert git(repo, "show", f"{second}:example.md") == git(
        mirror, "show", f"{projected}:example.md"
    )
    assert git(repo, "rev-list", "--max-parents=0", "HEAD").decode().strip() == first
    assert (
        git(mirror, "log", "--format=%ae").decode().splitlines() == [NEUTRAL_EMAIL] * 2
    )
    assert project_history(repo, mirror, second) == projected
    page.write_text("reviewed follow-up\n", encoding="utf8")
    third = commit(repo, "verified follow-up")
    follow_up = project_history(repo, mirror, third)
    assert follow_up != projected
    git(mirror, "merge-base", "--is-ancestor", projected, follow_up)


def test_audit_checks_deleted_paths_and_local_source_matches(tmp_path):
    repo = repository(tmp_path / "local")
    path = repo / ".env"
    path.write_text("LOCAL_SETTING=0\n", encoding="utf8")
    commit(repo, "historic configuration")
    path.unlink()
    private = tmp_path / "original.md"
    sentence = (
        "Private fixture text with a unique sequence of words that must be detected."
    )
    private.write_text(sentence, encoding="utf8")
    (repo / "data.md").write_text(sentence, encoding="utf8")
    last = commit(repo, "file replacement")
    result = inspect_history(repo, last, private_files=[private])
    assert result["identity_projection_required"]
    assert {x["type"] for x in result["findings"]} >= {
        "excluded-path",
        "retained-private-source-match",
    }
    assert result["commit_count"] == 2
