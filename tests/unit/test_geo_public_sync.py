import json
from hashlib import sha256

import pytest

from scripts import geo_github_sync, geo_public_sync
from scripts.geo_sync_audit import git
from tests.unit.test_geo_github_sync import commit, repository


def test_public_snapshot_inherits_only_the_public_base(tmp_path):
    remote = repository(tmp_path / "already-public")
    baseline = remote / "MASTER_REPORT.md"
    baseline.write_text("already public")
    base = commit(remote, "already public")
    source = repository(tmp_path / "official")
    visible = source / "MASTER_REPORT.md"
    visible.write_text("reviewed research")
    secret = source / "local-memo.md"
    secret.write_text("local memo copy")
    rev = commit(source, "local private title")
    approval = {
        "version": geo_public_sync.FORMAT,
        "remote_base": base,
        "local_revision": rev,
        "files": {"MASTER_REPORT.md": sha256(visible.read_bytes()).hexdigest()},
    }
    record = tmp_path / "approve.json"
    record.write_text(json.dumps(approval))
    files = geo_public_sync.reviewed_blobs(
        source, geo_public_sync.load_manifest(record), ()
    )
    result, changed = geo_public_sync.stage(remote, base, files)
    assert changed == ["MASTER_REPORT.md"]
    assert git(remote, "rev-list", "--parents", "-1", result).decode().split() == [
        result,
        base,
    ]
    assert (
        git(remote, "ls-tree", "-r", "--name-only", result).decode().splitlines()
        == changed
    )
    assert b"local private title" not in git(remote, "log", "--format=%B", result)


def test_public_mode_default_denies_other_paths_and_refuses_digest_update(tmp_path):
    for name in (
        "docs/../MASTER_REPORT.md",
        ".env",
        "research/raw/customer.md",
        "src/geo/model.onnx",
        "D:/tmp/private.py",
        "local_user_records.json",
    ):
        assert not geo_public_sync.safe_path(name)
    source = repository(tmp_path / "source")
    page = source / "MASTER_REPORT.md"
    page.write_text("reviewed only")
    rev = commit(source, "new version")
    with pytest.raises(ValueError, match="校验值"):
        geo_public_sync.reviewed_blobs(
            source,
            {
                "local_revision": rev,
                "files": {page.name: sha256(b"after review").hexdigest()},
            },
            (),
        )
    private = tmp_path / "local-private.md"
    phrase = "An authorized local document with uniquely identifiable private content"
    private.write_text(phrase)
    page.write_text(phrase)
    rev = commit(source, "private document example")
    with pytest.raises(ValueError, match="敏感"):
        geo_public_sync.reviewed_blobs(
            source,
            {
                "local_revision": rev,
                "files": {page.name: sha256(page.read_bytes()).hexdigest()},
            },
            (private,),
        )


def test_public_visibility_is_explicit_and_private_check_remains_default(monkeypatch):
    repositories = {
        "id": geo_github_sync.REPOSITORY_ID,
        "full_name": geo_github_sync.SLUG,
        "owner": {"login": geo_github_sync.SLUG.split("/")[0]},
        "clone_url": geo_github_sync.REMOTE_URL,
        "private": False,
        "visibility": "public",
        "default_branch": "main",
        "archived": False,
        "permissions": {"push": True},
    }
    monkeypatch.setattr(
        geo_github_sync, "shell", lambda *args, **kwargs: json.dumps(repositories)
    )
    assert not geo_github_sync.verify_target({}, visibility="public")["private"]
    with pytest.raises(ValueError, match="可见性"):
        geo_github_sync.verify_target({})
    repositories.update(visibility="private", private=True)
    assert geo_github_sync.verify_target({})["private"]
    with pytest.raises(ValueError, match="可见性"):
        geo_github_sync.verify_target({}, visibility="public")


def test_bt5_review_module_is_an_exact_path():
    assert geo_public_sync.safe_path("src/geo/studio/web/bt5.js")
    assert not geo_public_sync.safe_path("src/geo/studio/web/bt5.local.js")
    assert not geo_public_sync.safe_path("src/geo/studio/web/other.js")
    assert not geo_public_sync.safe_path("src/geo/studio/web/../web/bt5.js")
