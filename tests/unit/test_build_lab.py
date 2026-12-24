import json
from copy import deepcopy
from pathlib import Path

import pytest

from geo.build_lab import default_config, run_experiment
from geo.build_lab.contracts import Experiment
from geo.build_lab.stats import aggregate, power_curve, quantile, strata


def test_smoke_resume_freeze_and_checkpoint_tamper(tmp_path):
    cfg = default_config()
    r = run_experiment(cfg, tmp_path, max_tasks=2)
    assert r["done"] == 2 and r["status"] == "PAUSED" and r["summary"] == {}
    with pytest.raises(ValueError, match="configuration"):
        run_experiment(cfg | {"seed": 123}, tmp_path)
    result = run_experiment(cfg, tmp_path)
    assert result["done"] == 16 and result["status"] == "COMPLETED"
    assert result["summary"]["arms"]["A"]["n"] == 4
    assert all(
        r["exploration_prob"] is None and r["tokens"] <= r["budget"]
        for r in result["rows"]
    )
    assert result == run_experiment(cfg, tmp_path)
    saved = next((tmp_path / "units").glob("*.json"))
    item = json.loads(saved.read_bytes())
    item["row"]["tokens"] += 1
    saved.write_text(json.dumps(item))
    with pytest.raises(ValueError, match="checkpoint"):
        run_experiment(cfg, tmp_path)


def test_cancel_persists_progress_and_does_not_swallow(tmp_path):
    def progress(i, n):
        if i == 1:
            raise InterruptedError

    with pytest.raises(InterruptedError):
        run_experiment(default_config(), tmp_path, progress=progress)
    assert len(list((tmp_path / "units").glob("*.json"))) == 1
    assert len(list(tmp_path.glob("failure-*.json"))) == 1
    assert run_experiment(default_config(), tmp_path, max_tasks=0)["done"] == 1


def test_family_gold_and_offline_isolation(tmp_path):
    cfg = default_config()
    with pytest.raises(ValueError):
        run_experiment(cfg | {"url": "invalid"}, tmp_path)
    f = cfg["families"][0]
    for illicit in (
        f | {"authorized": False},
        f | {"partition": "train", "id": "copy"},
        f | {"queries": [f["queries"][0] | {"gold": ["不在证据里"]}], "id": "extra"},
    ):
        with pytest.raises(ValueError):
            Experiment.model_validate(cfg | {"families": [*cfg["families"], illicit]})
    cfg["families"][1]["partition"] = "dev"
    r = run_experiment(cfg, tmp_path)
    assert r["done"] == 12 and all(t["partition"] == "test" for t in r["rows"])


def test_balanced_fixed_pool_and_position_effect(tmp_path):
    cfg = json.loads(
        (Path(__file__).parents[2] / "configs/studio_lab_fixed.json").read_bytes()
    )
    result = run_experiment(cfg, tmp_path)
    left, right = result["rows"][:2]
    assert left["generation"] == right["generation"] == "SIMULATED_SELECTOR"
    assert left["position_bias"] == 1 and left["mock_selection"] == pytest.approx(1 / 3)
    assert [t["order"] for t in left["trials"]] == [t["order"] for t in right["trials"]]


def test_same_context_branches_and_changed_competitors(tmp_path):
    cfg = default_config()
    cfg["arms"] = [
        {"id": "A", "generation": "first"},
        {"id": "B", "generation": "overlap"},
        {"id": "C", "generation": "first"},
    ]
    cfg["families"][0]["co_versions"] = {"C": {"c1": "河谷写作课个人版价格。"}}
    result = run_experiment(cfg, tmp_path)
    x, y, z = result["rows"][:3]
    assert x["context_hash"] == y["context_hash"] != z["context_hash"]


def test_statistics_family_units_holm_missing_and_heterogeneity():
    rows = [
        {
            "family": f,
            "platform": "p",
            "industry": f,
            "query_id": i,
            "arm": a,
            "value": v,
        }
        for f, i, d in [("x", 0, 1), ("x", 1, 1), ("y", 0, 3)]
        for a, v in [("A", 0), ("B", d), ("C", d * 2)]
    ]
    report = aggregate(rows, metric="value")
    b = report["contrasts"]["B"]
    assert (
        b["n"] == 2 and b["paired_queries"] == 3 and b["mean"] == 2 and b["median"] == 2
    )
    assert (
        b["dz"] == pytest.approx(2**0.5)
        and b["p"] == 0.5
        and b["holm"] == 1
        and b["ci_95"] == (1, 3)
    )
    assert strata(rows, "industry", metric="value")["descriptive_range"] == {
        "B": 2,
        "C": 4,
    }
    rows[-1]["value"] = None
    masked = aggregate(rows, metric="value")
    assert (
        masked["arms"]["C"]["missing"] == 1
        and masked["arms"]["C"]["complete_mean"] is None
    )
    assert masked["contrasts"]["C"]["ci_95"] is None
    with pytest.raises(ValueError):
        aggregate([*rows, rows[0]], metric="value")
    with pytest.raises(ValueError):
        aggregate([*rows, rows[0] | {"platform": "p2"}], metric="value")


def test_simulation_and_bad_quantiles():
    assert quantile([4, 1, 3, 2], 0.25) == 1.75
    assert power_curve(0.0, 1.0, [2, 5, 6], trials=10)["first_at_target"] == 6
    for values, p in (([], 0.5), ([1], 2), ([float("inf")], 0.5)):
        with pytest.raises(ValueError):
            quantile(values, p)
    with pytest.raises(ValueError):
        power_curve(0.0, 1.0, [-1])


def test_import_environment_product_isolation_and_missing(tmp_path):
    record = {
        "family": "f",
        "arm": "A",
        "industry": "edu",
        "platform": "kimi",
        "product": "web",
        "model_version": "v1",
        "epoch": "d1",
        "observed": "2025-01-01",
        "evidence": "fixture",
        "authorization": "fixture",
        "authorized": True,
        "query_id": "q1",
        "state": "NOT_INDEXED",
        "value": None,
    }
    cfg = {
        "environment": "E5",
        "dataset": "synthetic",
        "version": "test",
        "protocol_ref": "fixture",
        "arms": ["A"],
        "metric": "M04",
        "records": [
            record,
            record | {"product": "mobile", "state": "OBSERVED", "value": 1.0},
        ],
    }
    result = run_experiment(cfg, tmp_path)
    assert (
        len(result["summary"]) == 2
        and result["summary"][0]["summary"]["arms"]["A"]["missing"] == 1
    )
    with pytest.raises(ValueError):
        run_experiment(cfg | {"metric": "M14"}, tmp_path)
    with pytest.raises(ValueError):
        run_experiment(cfg | {"records": [record | {"authorized": False}]}, tmp_path)
    with pytest.raises(ValueError):
        run_experiment(cfg | {"records": [record | {"value": 0}]}, tmp_path)


def test_planner_receives_no_gold(tmp_path):
    cfg = deepcopy(default_config())
    cfg.update(
        kind="planner",
        environment="E0",
        arms=[{"id": "A", "planner": "GREEDY"}, {"id": "B", "planner": "A_STAR"}],
    )
    for f in cfg["families"]:
        f["planning"] = {
            "source": "SYNTHETIC",
            "actions": [
                {"id": "x", "gain": -1, "provides": ["s"]},
                {"id": "y", "requires": ["s"], "gain": 9},
            ],
            "steps": 2,
            "budget": 2,
        }
    result = run_experiment(cfg, tmp_path)
    assert result["summary"]["contrasts"]["B"]["mean"] == 8
    assert all(row["source"] == "SYNTHETIC" for row in result["rows"])
    cfg["families"][0]["planning"]["gold"] = 1
    with pytest.raises(ValueError):
        Experiment.model_validate(cfg)
