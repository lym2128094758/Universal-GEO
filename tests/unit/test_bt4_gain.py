from pathlib import Path

import pytest

from scripts.bt3_gain_stats import observations
from scripts.bt4_gain import CANDIDATES, decide, frontier, partition, predict_fold
from scripts.bt4_gain_sampling import allocate, requests, simulate, stage
from scripts.bt4_gain_verify import discrimination, verify

SRC = Path("research/review/core-breakthrough003")
PUBLIC = Path("research/review/core-breakthrough004")


def test_held_out_labels_do_not_change_predictions():
    rows = [r for r in observations(SRC) if r["eligible"] and not r["role"]]
    altered = [
        r
        | {
            "adopted": 0,
            "correct": 0,
            "joint": 0,
            "packed_target": 0,
            "target": 0,
            "supported": 0,
            "evidence_rr": 9,
            "bm25": -9,
            "competitors": 80,
        }
        if partition(r["family"], 0) == "test"
        else r
        for r in rows
    ]
    a, fa = predict_fold(rows, 0)
    b, fb = predict_fold(altered, 0)
    assert fa == fb and all(x | {"label": 0} == y for x, y in zip(a, b, strict=True))
    assert {x["family"] for x in a} == {
        r["family"] for r in rows if partition(r["family"], 0) == "test"
    }


def test_no_rescaling_missing_design_or_future_labels():
    row = {k: 0 for k in CANDIDATES}
    for changed in ({"joint": 1}, {"cost": None}):
        with pytest.raises(ValueError):
            decide([row | changed], {}, {})


def test_dominance_is_not_lexicographic():
    candidates = [(1, 1), (0, 0), (0.5, 2), (1, 0.5)]
    assert frontier(candidates, tuple) == [(1, 1), (0.5, 2)]


def test_missing_recall_and_non_nested_states_preserved():
    rows = observations(SRC)
    assert all(stage(r)["R"] is None for r in rows)
    assert any(stage(r)["correct_without_joint"] for r in rows)
    assert sum(stage(r)["quote_without_use"] for r in rows) > 0


def test_sampling_deduplicates_and_excludes_pilot():
    data = observations(SRC)
    units = requests(data)
    assert len(units) == 1787
    for method in ("srs", "neyman", "proportional"):
        report, draw = simulate(units, 40, method, 10)
        assert report["population"] == 1442
        assert len({r["request"] for r in draw}) == 40
        assert all(int(r["family"][1:]) % 5 and 0 < r["pi"] <= 1 for r in draw)
    with pytest.raises(ValueError):
        allocate({"a": 10}, {"a": 0}, 4)
    with pytest.raises(ValueError):
        requests(data + [data[0] | {"adopted": 1 - data[0]["adopted"]}])


def test_ties_and_independent_recount():
    assert discrimination([(0.2, 1), (0.2, 0), (0.2, 0)]) == pytest.approx((0.5, 1 / 3))
    assert verify(PUBLIC)["changed"] == 126


def test_cached_failure_recovery_and_closed_tier(tmp_path):
    from scripts.bt4_gain_schedule import cached

    attempts = []

    def worker():
        attempts.append(1)
        if len(attempts) < 2:
            raise OSError("transient")
        return {"ok": True}

    assert cached(tmp_path, "v", 2, 12, worker) == ({"ok": True}, 2)
    assert cached(tmp_path, "v", 2, 12, worker) == ({"ok": True}, 0)
    assert len(attempts) == 2
    with pytest.raises(ValueError):
        cached(tmp_path, "v", 3, 12, worker)
    next(tmp_path.glob("*.json")).write_text('{"ref":"bad"}')
    with pytest.raises(ValueError):
        cached(tmp_path, "v", 2, 12, worker)
