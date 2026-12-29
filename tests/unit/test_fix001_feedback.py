"""Disjoint read-only evaluation, version replay and authorization faults."""

import pytest

from scripts.bt_history import table
from scripts.fix001_feedback import HUB, PREV, independent_models, quality
from scripts.fix001_feedback_holdout import tally
from scripts.fix001_feedback_lifecycle import cases, graph


def observation():
    return {
        "split": "train",
        "family": "T1",
        "arm": "A0",
        "parsed": 1,
        "correct": 1,
        "strict": 0,
        "y": 0,
        "request": "a",
        "operation": "base",
        "business": None,
    }


def test_target_identity_and_reuse():
    a = observation()
    b = a | {"arm": "A1", "request": "b", "strict": 1, "y": 0.5, "operation": "qa"}
    c = a | {"arm": "A2", "request": "c", "operation": "lead"}
    d = b | {"arm": "A3"}
    s = quality([a, b, c, d])[0]
    assert (
        s["comparisons"] == 2 and s["unique_request_pairs"] == s["unique_unequal"] == 1
    )
    for corrupt in [
        b | {"arm": "A4", "y": 0},
        b | {"arm": "A4", "parsed": 0},
        b | {"family": "T2"},
        b | {"arm": "A4", "split": "test"},
        b,
    ]:
        with pytest.raises(ValueError):
            quality([a, b, c, corrupt])


def test_no_imputation_or_train_leakage():
    base = observation()
    miss = base | {"arm": "A1", "parsed": 0, "y": None, "request": "b"}
    assert quality([base, miss])[0]["observed"] == 0
    with pytest.raises(ValueError):
        quality([base, miss | {"y": 0}])


def scored():
    a = {
        "family": "F01",
        "arm": "B0",
        "variant_id": "base",
        "cohort": "natural",
        "operation": "none",
        "changed": 0,
        "recommendable": 1,
        "role": 0,
        "parsed": 1,
        "correct": 1,
        "adopted": 0,
    }
    x = a | {
        "arm": "B1",
        "variant_id": "e1",
        "operation": "qa",
        "changed": 1,
        "adopted": 1,
    }
    y = x | {"arm": "B8", "variant_id": "e2", "operation": "lead", "adopted": 0}
    return [a, x, y]


def test_same_body_not_double_counted():
    a, x, y = scored()
    rows = [a, x, y, x | {"arm": "B3"}]
    r = tally(rows + [z | {"role": 1} for z in rows])[0]
    assert (
        r["two_recommended"]
        == r["two_scored"]
        == r["distinct_pairs"]
        == r["cross_query_pairs"]
        == 1
    )
    assert r["strict_diff"] == r["strict_diff_other_op"] == 1 and r["answer_diff"] == 0
    assert r["production"] == r["train_rows"] == 0


@pytest.mark.parametrize(
    "data",
    [
        {"arm": "B0"},
        {"cohort": "opportunity"},
        {"variant_id": "base"},
        {"recommendable": "missing"},
        {"role": 3},
    ],
)
def test_holdout_rejects_misleading_arms(data):
    a, x, y = scored()
    with pytest.raises(ValueError):
        tally([a, x, y | data])


def test_holdout_missing_and_danger_excluded():
    a, x, y = scored()
    r = tally([a, x, y | {"parsed": 0}])[0]
    assert (
        r["two_recommended"] == 1
        and r["two_scored"] == 0
        and r["missing_primary_edits"] == 1
    )
    assert not tally([a, x, y | {"recommendable": 0}])[0]["two_recommended"]
    with pytest.raises(ValueError):
        tally([a, x, y, x | {"arm": "B4", "adopted": 0}])
    with pytest.raises(ValueError):
        tally([a, x, y, a | {"role": 1}, x | {"role": 1, "variant_id": "e2"}])


def test_all_lifecycle_edges_fail_closed_without_evidence():
    edges = graph()
    assert len(edges) == 196 and sum(x["edge"] for x in edges) == 21
    assert sum(x["missing_resolver"] == "DENIED" for x in edges) == 8
    assert all(x["written"] == 0 for x in edges)
    assert [{k: str(v) for k, v in r.items()} for r in edges] == table(
        HUB / "fix11-transitions.csv"
    )
    rows = cases()
    assert [
        {k: "" if v is None else str(v) for k, v in x.items()} for x in rows
    ] == table(HUB / "fix11-faults.csv")
    old = {x["case"]: x for x in rows}
    assert (
        old["withdraw_scope"]["retained"]
        == old["no_proxy"]["retained"]
        == old["no_machine_label"]["retained"]
        == 0
    )
    assert old["fresh_scope_reverified"]["status"] == "SHADOW"
    assert old["contradictory_id"]["status"] == "REJECTED"


def test_reproduce_scores_and_rollbacks():
    results = independent_models(table(PREV / "v4-predictions.csv"))
    assert [
        {k: "" if v is None else str(v) for k, v in r.items()} for r in results
    ] == table(HUB / "fix11-models.csv")
    versions = table(HUB / "fix11-rollback.csv")
    history = table(PREV / "v4-versions.csv")
    assert [v["mae"] for v in versions] == [r["mae"] for r in history]
    assert float(versions[1]["mae"]) > float(versions[0]["mae"])
    assert all(
        versions[i]["same_as_initial"] == versions[i]["complete_outputs"] == "80"
        for i in (0, 2, 5)
    )
    assert versions[0]["version"] == versions[-1]["version"] == "initial"
    assert all(x["production"] == "False" for x in versions)
