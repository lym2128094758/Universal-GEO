import csv
import json
from collections import defaultdict
from pathlib import Path

import pytest

from geo.studio.v4_sampling import POLICIES, Schedule, Signals, probabilities

ROOT = Path(__file__).resolve().parents[2] / "research/review/engine-v4"


def test_budget_retry_resume(tmp_path):
    p = tmp_path / "ledger.json"

    def load():
        return Schedule(p, "v1", [2] * 7 + [0])

    calls = []

    def compute():
        calls.append(1)
        if len(calls) == 1:
            raise TimeoutError
        return {"ok": True}

    assert (
        load().dispatch(1, 1, compute) == load().dispatch(1, 1, compute) == {"ok": True}
    )
    assert len(calls) == 2
    with pytest.raises(RuntimeError):
        load().dispatch(1, 2, compute)
    with pytest.raises(PermissionError):
        load().dispatch(7, "unauthorized", compute)
    with pytest.raises(ValueError):
        Schedule(p, "v2", [2] * 7 + [0])
    with pytest.raises(ValueError):
        Schedule(p, "v1", [2] * 8)
    data = json.loads(p.read_text())
    data["jobs"] = {}
    p.write_text(json.dumps(data))
    with pytest.raises(ValueError):
        load()


@pytest.mark.parametrize("policy", POLICIES)
def test_probability_support(policy):
    a = Signals(0, 0, 0, 0, 0, 1, 0)
    b = Signals(1, 1, 1, 1, 1, 1, 1)
    mass = probabilities([a, b], policy)
    assert min(mass) >= 0.15 / 2 and sum(mass) == pytest.approx(1)
    assert probabilities([a, a], policy) == [0.5, 0.5]
    with pytest.raises(ValueError):
        probabilities([a], policy, 0)


def table(name):
    with (ROOT / ("v4-" + name + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def test_prospective_exploration_and_equal_budgets():
    log = defaultdict(list)
    for r in table("draws"):
        k = r["seed"], r["policy"]
        log[k].append(r)
        p = float(r["conditional_probability"])
        assert 0.15 / int(r["pool"]) <= p <= 1
        if r["draw"] == "random":
            assert p == pytest.approx(1 / int(r["pool"]))
        assert bool(r["delta"]) == bool(int(r["observed"]))
    assert len(log) == 50
    for (seed, _), rows in log.items():
        assert len(rows) == len({(r["family"], r["arm"]) for r in rows}) == 90

        def keys(seq):
            return [(r["family"], r["arm"]) for r in seq[:30]]

        assert keys(rows) == keys(log[seed, "random"])
    for r in table("trials"):
        rows = log[r["seed"], r["policy"]][: int(r["budget"])]
        assert sum(int(x["observed"]) for x in rows) == int(r["valid"])
        assert sum(float(x["delta"] or 0) != 0 for x in rows) == int(r["nonzero"])
        assert float(r["tokens"]) / int(r["valid"]) == pytest.approx(
            float(r["tokens_per_valid"])
        )
    assert not {r["family"] for r in table("draws")} & {
        r["family"] for r in table("predictions")
    }


def test_fidelities_are_separate():
    levels = table("levels")
    assert len(levels) == 8 and levels[7]["origin"] == "disabled"
    assert levels[6]["origin"] == "separate_blind_review" and not levels[6]["score"]
    assert len(table("transfer")) == 48
