import pytest

from scripts import geo_public_sync, geo_review, geo_sync_audit


def test_independent_evidence():
    result = geo_review.check()
    assert result["scores"] == 2552 and result["main"]["A5"] == [124, 51, 22]
    assert result["links"] >= 80


def test_reviewed_caps_only(tmp_path):
    for name in geo_sync_audit.CAPTURES:
        raw = (geo_review.ROOT / name).read_bytes()
        assert geo_public_sync.safe_path(name)
        assert geo_sync_audit.reviewed_capture(name, raw)
        assert not geo_sync_audit.reviewed_capture(name, raw + b"extra")
        assert not geo_sync_audit.reviewed_capture("other.png", raw)
        dest = tmp_path / name
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_bytes(b"not a capture")
        assert geo_sync_audit.inspect_worktree(tmp_path, [name])
    assert geo_public_sync.safe_path("src/geo/studio/web/deep3.js")
    for path in [
        "src/geo/studio/web/other.js",
        "research/review/other.png",
        "research/review/raw/body.json",
        "research/review/a.zip",
        "research/review/a.html",
    ]:
        assert not geo_public_sync.safe_path(path)


def test_missing_and_escaping_links(tmp_path):
    page = tmp_path / "entry.md"
    for target in ("missing.md", "../", "file:///tmp/path", "/outside"):
        page.write_text(f"[case]({target})")
        with pytest.raises(ValueError):
            geo_review.links(tmp_path, ["entry.md"])


def test_worktree_newlines_and_changed_bytes(tmp_path):
    path = tmp_path / "t.md"
    path.write_bytes(b"one\r\n")
    a = geo_review.record(tmp_path, ["t.md"])
    path.write_bytes(b"one\n")
    assert geo_review.record(tmp_path, ["t.md"]) == a
    path.write_bytes(b"other\n")
    assert geo_review.record(tmp_path, ["t.md"]) != a


def test_independent_snapshot_refuses_detached_revision_or_digest(
    tmp_path, monkeypatch
):
    from hashlib import sha256

    from scripts import geo_github_sync as sync
    from tests.unit.test_geo_github_sync import commit, repository

    repo = repository(tmp_path / "source")
    page = repo / "page.md"
    page.write_bytes(b"example")
    rev = commit(repo, "test")
    manifest = {"files": {"page.md": sha256(b"example").hexdigest()}}
    monkeypatch.setattr(geo_review, "check", lambda path: {"links": 1})
    assert sync.verify_snapshot(repo, rev, manifest)["files"] == 1
    with pytest.raises(ValueError, match="提交"):
        sync.verify_snapshot(repo, "invalid", manifest)
    manifest["files"]["page.md"] = sha256(b"changed").hexdigest()
    with pytest.raises(ValueError, match="摘要"):
        sync.verify_snapshot(repo, rev, manifest)


def test_remote_fetch_retries_are_bounded(monkeypatch):
    import subprocess

    from scripts import geo_github_sync as sync

    calls = []

    def fail(*a, **kwargs):
        calls.append(1)
        raise subprocess.CalledProcessError(1, "git")

    monkeypatch.setattr(sync, "shell", fail)
    monkeypatch.setattr(sync.time, "sleep", lambda delay: None)
    with pytest.raises(ValueError, match="三次"):
        sync.fetch_checked(["git", "fetch"], geo_review.ROOT, {})
    assert len(calls) == 3
