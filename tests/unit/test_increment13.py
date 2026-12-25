"""All DR2 fixtures are synthetic and under pytest's private temporary directory."""

import json
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256
from threading import Barrier

import pytest

from geo.studio import dr2, increment13
from geo.studio.increment13 import create_delta, restore_delta, verify_delta
from scripts.increment13_eval import mock_full, signatures


def _replace_json(folder, name, obj):
    data = json.dumps(obj, ensure_ascii=False).encode()
    (folder / f"{name}.json").write_bytes(data)
    pin = sha256(data).hexdigest()
    (folder / f"{name}.sha256").write_text(pin, encoding="ascii")
    return pin


def _parent_pair(tmp_path):
    return mock_full(tmp_path / "full"), mock_full(tmp_path / "full", updated=True)


@pytest.fixture
def case(tmp_path):
    parent, current = _parent_pair(tmp_path)
    report = create_delta(parent, current, tmp_path / "delta")
    return parent, current, tmp_path / "delta" / report["id"], report


def test_read_only_roundtrip_and_delta_omits_unchanged_or_removed_payloads(
    case, tmp_path
):
    parent, current, delta, report = case
    original = (signatures(parent), signatures(current), signatures(delta))
    assert (report["changed"], report["reused"], report["removed"]) == (3, 4, 1)
    assert report["copied_bytes"] < report["full_bytes"]
    assert verify_delta(parent, delta, expected_sha256=report["sha256"]) == report
    assert len(signatures(delta / "payload")) == 3
    out = tmp_path / "restored"
    result = restore_delta(parent, delta, out, expected_sha256=report["sha256"])
    final = out / current.name
    assert result["materialized"] and not result["database_restored"]
    assert signatures(final) == signatures(current)
    assert dr2.inspect_manifest(final) == dr2.inspect_manifest(current)
    assert (signatures(parent), signatures(current), signatures(delta)) == original
    with pytest.raises(ValueError, match="禁止覆盖"):
        restore_delta(parent, delta, out, expected_sha256=report["sha256"])
    assert signatures(final) == original[1]


def test_no_changes_still_reconstructs_new_identity_and_manifest(tmp_path):
    base = mock_full(tmp_path / "full")
    target = mock_full(tmp_path / "full")
    r = create_delta(base, target, tmp_path / "delta")
    delta = tmp_path / "delta" / r["id"]
    assert r["changed"] == r["removed"] == r["copied_bytes"] == 0
    assert not (delta / "payload").exists()
    restore_delta(base, delta, tmp_path / "out", expected_sha256=r["sha256"])
    assert signatures(tmp_path / "out" / target.name) == signatures(target)


def test_absent_or_rebound_parent_must_fail_without_materialization(case, tmp_path):
    parent, current, delta, report = case
    pin = report["sha256"]
    out = tmp_path / "out"
    with pytest.raises(ValueError):
        restore_delta(
            tmp_path / "missing" / parent.name, delta, out, expected_sha256=pin
        )
    with pytest.raises(ValueError):
        restore_delta(current, delta, out, expected_sha256=pin)
    m = dr2.inspect_manifest(parent)
    m["created"] = "2026-02-02T00:00:00Z"
    _replace_json(parent, "manifest", m)
    with pytest.raises(ValueError, match="父本摘要"):
        restore_delta(parent, delta, out, expected_sha256=pin)
    assert not out.exists()


@pytest.mark.parametrize(
    "kind", ["parent", "new", "target", "list", "extra", "missing"]
)
def test_corrupt_or_unregistered_input_is_rejected(case, tmp_path, kind):
    parent, _, delta, r = case
    if kind == "parent":
        (parent / "database/geo_studio.events.copy").write_bytes(b"changed\n")
    if kind == "new":
        (delta / "payload/runs/study/report.txt").write_bytes(b"changed")
    if kind == "target":
        (delta / "target.json").write_bytes(b"{}")
    if kind == "list":
        # Changing both the checksum and its adjacent sidecar does not change the independent pin.
        m = json.loads((delta / "delta.json").read_bytes())
        m["removed"] = []
        _replace_json(delta, "delta", m)
    if kind == "extra":
        (delta / "untracked.bin").write_bytes(b"not declared")
    if kind == "missing":
        (delta / "payload/runs/study/report.txt").unlink()
    out = tmp_path / "out"
    with pytest.raises(ValueError):
        restore_delta(parent, delta, out, expected_sha256=r["sha256"])
    assert not out.exists()


@pytest.mark.parametrize(
    "name",
    [
        "runs/../../escape",
        "runs/../escape",
        "runs/..\\escape",
        "runs/test:stream",
        "runs//double",
        "runs/./dot",
        "runs/NUL.txt",
        "D:/elsewhere",
        "/absolute",
        "runs/END.",
    ],
)
def test_unsafe_members_rejected_before_any_output(tmp_path, name):
    base, current = _parent_pair(tmp_path)
    m = dr2.inspect_manifest(current)
    m["files"][name] = sha256(b"fake").hexdigest()
    _replace_json(current, "manifest", m)
    with pytest.raises(ValueError):
        create_delta(base, current, tmp_path / "delta")
    assert not (tmp_path / "delta").exists()


def test_wrong_row_count_or_digest_with_correct_outer_sha_rejected(tmp_path):
    base, current = _parent_pair(tmp_path)
    m = dr2.inspect_manifest(current)
    m["data"]["geo_studio.records"]["rows"] += 1
    _replace_json(current, "manifest", m)
    with pytest.raises(ValueError, match="行数"):
        create_delta(base, current, tmp_path / "delta")


def test_output_not_nested_under_source(case, tmp_path):
    parent, current, delta, r = case
    with pytest.raises(ValueError, match="嵌套"):
        create_delta(parent, current, parent / "diff")
    with pytest.raises(ValueError, match="嵌套"):
        restore_delta(parent, delta, delta / "restored", expected_sha256=r["sha256"])
    assert not (parent / "diff").exists() and not (delta / "restored").exists()


def test_mid_copy_failure_does_not_publish_partial_snapshot(
    case, tmp_path, monkeypatch
):
    parent, current, delta, r = case
    original = increment13._copy_checked
    calls = 0

    def interrupt(folder, name, expected, to=None):
        nonlocal calls
        if to is not None:
            calls += 1
            if calls == 3:
                raise OSError("simulated volume failure")
        return original(folder, name, expected, to)

    saved = signatures(parent), signatures(current), signatures(delta)
    monkeypatch.setattr(increment13, "_copy_checked", interrupt)
    out = tmp_path / "out"
    with pytest.raises(OSError, match="volume"):
        restore_delta(parent, delta, out, expected_sha256=r["sha256"])
    assert calls == 3 and not list(out.iterdir())
    assert saved == (signatures(parent), signatures(current), signatures(delta))


def test_two_concurrent_restores_publish_at_most_one_complete_target(case, tmp_path):
    parent, current, delta, r = case
    out = tmp_path / "out"
    gate = Barrier(2)

    def worker(_):
        gate.wait(timeout=8)
        try:
            restore_delta(parent, delta, out, expected_sha256=r["sha256"])
            return True
        except (ValueError, OSError):
            return False

    with ThreadPoolExecutor(2) as pool:
        assert sum(pool.map(worker, range(2))) == 1
    assert list(out.iterdir()) == [out / current.name]
    assert signatures(out / current.name) == signatures(current)


def test_cli_round_trip_and_long_object_paths(tmp_path):
    from geo.studio.increment13 import checked_root
    from scripts.geo_delta import operate

    # Real nested object names contain two 64-character identifiers. Exercise
    # the same total length without touching the user's LocalAppData backups.
    root = tmp_path / ("studio-" + "x" * 65)
    full = checked_root(root) / "recovery/backup"
    parent, current = mock_full(full), mock_full(full, updated=True)
    row = operate(root, "create", parent.name, current.name)
    assert (
        operate(root, "check", parent.name, row["id"], row["sha256"])["verified"]
        == "MATCH"
    )
    with pytest.raises(ValueError):
        operate(root, "materialize", parent.name, row["id"], None)
    rebuilt = operate(root, "materialize", parent.name, row["id"], row["sha256"])
    target = (
        checked_root(root)
        / "recovery/delta-drills"
        / rebuilt["run_id"]
        / "recovery/backup"
        / current.name
    )
    assert signatures(current) == signatures(target)
    assert not rebuilt["database_restored"]
