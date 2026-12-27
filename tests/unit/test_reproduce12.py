"""Full synthetic reproduction versus the independently runnable Python-only kit."""

import csv
import json
import subprocess
import sys
from copy import deepcopy
from xml.etree import ElementTree

import pytest

from geo.studio.lab2_design import execute_study, freeze
from geo.studio.paper12 import encode, paired, verify
from scripts.reproduce12 import export, rerun

SPACE = "test-paper12"


@pytest.fixture(scope="module")
def bundle():
    frozen = freeze(None, SPACE, {"arms": ["A", "B"], "preregister": True, "seed": 42})
    result = execute_study(None, {"space": SPACE, "payload": frozen}, lambda _: None)
    return json.loads(encode({"registration": frozen, "result": result}))


def test_standalone_offline_recalculation_and_incomplete_evidence(bundle, tmp_path):
    src = tmp_path / "input.json"
    src.write_bytes(encode(bundle))
    root = tmp_path / "reproduction"
    stats = export(src, SPACE, root)
    assert stats["p"] == 0.125 and stats["n"] == 4 and stats["pairs"] == 8
    assert stats["effect"] == -1 and stats["dz"] is None and stats["ci"] == [-1, -1]
    run = subprocess.run(
        [sys.executable, "-I", "-S", str(root / "verify.py")],
        cwd=tmp_path,
        capture_output=True,
        check=True,
    )
    assert run.stdout.startswith(b"MATCH")
    data = json.loads((root / "tables.json").read_bytes())
    assert len(data["tables"]) == 9 and data["qc"] == "REVIEW"
    for item in data["tables"]:
        path = root / "tables" / (item["id"] + ".csv")
        with path.open(encoding="utf-8-sig", newline="") as f:
            rows = list(csv.reader(f))
        assert rows[0] == item["columns"] and len(rows) == len(item["rows"]) + 1
    for index in (1, 2, 5):
        assert all(row[-1] == "NOT_RUN" for row in data["tables"][index]["rows"])
    assert all(row[-2:] == [None, None] for row in data["tables"][3]["rows"])
    assert len(data["tables"][6]["rows"]) == 8
    assert data["tables"][-1]["rows"][0][1] == bundle["registration"]["id"]
    assert ElementTree.parse(root / "effect.svg").getroot().tag.endswith("svg")
    with pytest.raises(ValueError, match="empty output"):
        export(src, SPACE, root)
    for target in (
        "input/paired.json",
        "config.json",
        "audit.json",
        "verify.py",
        "tables/01_main.csv",
        "paper.tex",
        "effect.svg",
    ):
        path = root / target
        raw = path.read_bytes()
        path.write_bytes(raw + b" ")
        with pytest.raises(ValueError):
            verify(root)
        path.write_bytes(raw)
    assert verify(root) == stats


def test_original_registration_and_trace_identity_must_hold(bundle):
    with pytest.raises(ValueError):
        rerun(bundle, "wrong-project")
    miss = deepcopy(bundle)
    miss["result"]["rows"][0]["retrieved"] = []
    with pytest.raises(ValueError):
        rerun(miss, SPACE)
    fake = deepcopy(bundle)
    fake["result"]["industry"] = {}
    with pytest.raises(ValueError, match="full local experiment"):
        rerun(fake, SPACE)
    fake = deepcopy(bundle)
    fake["registration"]["config"]["dataset"] = "project"
    with pytest.raises(ValueError, match="synthetic"):
        rerun(fake, SPACE)


def test_missing_values_duplicate_assignments_and_report_tampering_are_rejected(bundle):
    exp, _ = rerun(bundle, SPACE)
    cfg = {"registration": bundle["registration"], "experiment": exp}
    for bad in (None, True, -0.25, 1.2, float("nan")):
        changed = deepcopy(bundle)
        changed["result"]["rows"][0]["evidence_coverage"] = bad
        with pytest.raises(ValueError, match="outcome"):
            paired(changed, cfg)
    changed = deepcopy(bundle)
    changed["result"]["rows"][1] = changed["result"]["rows"][0]
    with pytest.raises(ValueError, match="duplicate"):
        paired(changed, cfg)
    for key, value in (("p", 0), ("n", 8), ("ci_95", [0, 0]), ("dz", 0)):
        changed = deepcopy(bundle)
        changed["result"]["summary"]["contrasts"]["B"][key] = value
        with pytest.raises(ValueError, match="inference"):
            paired(changed, cfg)


def test_archive_lock_does_not_inherit_parent_git(monkeypatch):
    from pathlib import Path

    from scripts import reproduce12

    original = Path.exists
    marker = reproduce12.PROJECT / ".git"
    monkeypatch.setattr(
        Path, "exists", lambda path: False if path == marker else original(path)
    )
    monkeypatch.setattr(
        reproduce12, "git", lambda *args: pytest.fail("borrowed Git history")
    )
    result = reproduce12.source_lock()
    assert (
        result["base_commit"]
        is result["executor_commit"]
        is result["qc_commit"]
        is None
    )
    assert "scripts/reproduce12.py" in result["source_sha256"]
    assert len(result["source_tree"]) == 64
