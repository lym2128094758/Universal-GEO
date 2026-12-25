"""Resume requires the original protocol and its deterministic allocation."""

import json
from pathlib import Path

import pytest

from geo.build_lab import default_config, run_experiment


def snapshot(root: Path):
    return {p.relative_to(root): p.read_bytes() for p in root.rglob("*") if p.is_file()}


@pytest.mark.parametrize(
    "case",
    [
        "missing",
        "duplicate",
        "arm",
        "time",
        "family",
        "order",
        "mechanism",
        "missing_list",
        "unexpected",
    ],
)
def test_changed_assignment_aborts_before_checkpoint_writes(tmp_path, case):
    config = default_config()
    run_experiment(config, tmp_path, max_tasks=1)
    path = tmp_path / "registration.json"
    data = json.loads(path.read_bytes())
    assignments = data["assignments"]
    first = assignments[0]
    match case:
        case "missing":
            assignments.pop()
        case "duplicate":
            assignments[-1] = first
        case "arm":
            first["arm_id"] = "other"
        case "time":
            first["assigned_at"] = "2000-01-01T00:00:00Z"
        case "family":
            first["family_id"] = assignments[-1]["family_id"]
        case "order":
            assignments.reverse()
        case "mechanism":
            first["decision_mechanism"] = "randomized_experiment"
        case "missing_list":
            del data["assignments"]
        case "unexpected":
            first["extra"] = True
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf8")
    before = snapshot(tmp_path)
    with pytest.raises(ValueError, match="allocation"):
        run_experiment(config, tmp_path)
    assert snapshot(tmp_path) == before


def test_existing_allocation_accepts_cosmetic_json_changes(tmp_path):
    config = default_config()
    run_experiment(config, tmp_path, max_tasks=2)
    path = tmp_path / "registration.json"
    path.write_text(
        json.dumps(json.loads(path.read_bytes()), sort_keys=True), encoding="utf8"
    )
    reg = path.read_bytes()
    result = run_experiment(config, tmp_path)
    assert result["status"] == "COMPLETED" and result["done"] == 16
    assert path.read_bytes() == reg
