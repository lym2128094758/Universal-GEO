"""Independent checks against the public anonymous rows."""

from collections import Counter
from itertools import combinations
from pathlib import Path

from scripts.fix001_audit import audit, blockers, load, summarize

HUB = Path(__file__).resolve().parents[2] / "research/review/engine-v4-fix001"


def test_frozen_histories_are_separate():
    z = audit(HUB)
    assert z["older"]["oava"] == 643 and z["older"]["new"] == 627
    assert z["primary"]["oracle_all"] == 59 and z["primary"]["oracle_common"] == 28
    assert [z["primary"][k] for k in ("win", "loss", "tie")] == [11, 23, 226]
    assert abs(z["primary"]["p"] - 0.05761267291381955) < 1e-12
    assert [z["secondary"][k] for k in ("win", "loss", "tie")] == [8, 5, 148]


def test_independent_intersections():
    rows = load(HUB / "fix01-matrix.csv")
    assert len({(r["family"], r["text_id"]) for r in rows}) == 2129
    assert len({r["family"] for r in rows}) == 259
    proof = {k for k, r in enumerate(rows) if r["proof"] == "AUTO_PASS"}
    wp = {k for k, r in enumerate(rows) if r["wp"] == "PASS"}
    shadow = {k for k, r in enumerate(rows) if r["shadow"] == "PASS"}
    proxy = {
        k for k, r in enumerate(rows) if min(float(r["main"]), float(r["aux"])) >= 0
    }
    assert not proof & shadow
    assert len(proof & wp) == 20
    assert len(wp & shadow) == 476
    assert len(wp & shadow & proxy) == 375
    assert len(proxy) == 1571
    assert sum(rows[k]["hard_signal"] == "1" for k in proxy) == 618
    for col in range(1, 27):
        assert all(r[f"s{col:02}"] for r in rows)


def test_ablation_independent_no_production_grant():
    rows = load(HUB / "fix01-matrix.csv")
    counters = Counter(frozenset(r["blockers"].split("|")) for r in rows)
    for x in load(HUB / "fix01-ablation.csv"):
        keys = x["assumed"].split("|")
        covered = sum(
            counters[frozenset(part)]
            for k in range(1, len(keys) + 1)
            for part in combinations(keys, k)
        )
        assert int(x["candidates"]) == covered and x["grants"] == "0"
    assert sum(len(s) == 1 for s in counters) == 2


def test_qa_short_circuit_is_not_support():
    qa = load(HUB / "fix01-qa.csv")
    assert [r["family"] for r in qa if r["checked"] == "0"] == ["N211"]
    assert [r["family"] for r in qa if r["premise"] == "1"] == ["N117"]
    assert (
        sum(
            r["time_anywhere"] == "1" and r["life_local"] == r["stale_local"] == "0"
            for r in qa
        )
        == 125
    )


def test_independent_proxy_and_composite_checks():
    r = {
        "s17": 1,
        "s13": 1,
        "s14": 0,
        "shadow": "PASS",
        "s18": 1,
        "s19": 1,
        "not_rewrite": 1,
        "s10": 1,
        "s20": 1,
        "s21": 1,
        "main": 0,
        "aux": 1,
        "text_id": 1,
        "family": "sample",
        "hard_signal": 0,
    }
    assert blockers(r) == {"wp13"}
    raw = summarize([r, r | {"shadow": "BLOCK", "hard_signal": 1}])
    assert [row["candidates"] for row in raw["ablation"]] == [1, 0, 2]
    assert raw["ablation"][-1]["no_hard_signal"] == 1
    assert blockers(r | {"s14": 1, "s21": 0}) == {"aux"}
    assert blockers(r | {"s14": 1, "s17": 0, "s19": 0}) == {"document", "cost"}
