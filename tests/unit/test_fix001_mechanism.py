import pytest

from scripts.fix001_mechanism import BUDGETS, Cosine, equalize
from scripts.fix001_mechanism_answers import reversed_context
from scripts.fix001_mechanism_grid import conditions, observe
from scripts.fix001_mechanism_stats import comparison, costs


def test_fixed_length_uses_encoded_size_and_fails_closed():
    def size(text):
        return sum(2 if a == "◇" else 1 for a in text)

    def render(mask):
        return "问：" + mask + "\n答：完整事实。"

    equal = equalize(render, size(render("什么情况")), size)
    assert size(equal) == size(render("什么情况")) and "什么情况" not in equal
    with pytest.raises(ValueError):
        equalize(render, 0, size)


def test_order_reversal_preserves_mapping_and_truncated_bytes():
    snap = {
        "parts": {"1": "甲", "2": "乙", "3": "丙"},
        "roles": {"1": "T1", "2": "C2", "3": "C3"},
        "used": 3,
    }
    reverse = reversed_context(snap)
    assert reverse["parts"]["1"] == "丙" and reverse["roles"]["1"] == "C3"
    assert reverse["used"] == 3 and reversed_context(reverse) == snap
    assert snap["parts"]["1"] == "甲" and snap["roles"]["1"] == "T1"


def test_execution_grid_holds_cutoffs_and_comparators():
    trials = conditions()
    assert len(trials) == 41
    for x in ("GE-01", "GE-02", "GE-03", "GE-04", "GE-05", "GE-06"):
        assert all(
            trials[f"{x}:{b}"].budget == b and trials[f"{x}:{b}"].engine == x
            for b in BUDGETS
        )
    assert trials["rrf_only:256"].rerank == 0 and trials["GE-04:256"].rerank == 12
    assert trials["single"].competitors == 0 and trials["four"].competitors == 4
    assert trials["reverse"].engine == "GE-02" and trials["reverse"].order == "reverse"


def test_target_evidence_not_awarded_for_other_source():
    ref = {
        "query": "价格多少",
        "fact": "定价百元",
        "answers": ["百元"],
        "context": "定价百元",
    }
    snap = {
        "parts": {"1": "定价百元", "2": "无"},
        "roles": {"1": "C1", "2": "T1"},
        "used": 5,
    }
    x = observe(snap, ref)
    assert (x["other_units"], x["target_units"], x["hit"], x["fact_units"]) == (
        4,
        1,
        0,
        0,
    )
    snap["roles"] = {"1": "T1", "2": "C1"}
    x = observe(snap, ref)
    assert (x["first"], x["hit"], x["literal"], x["fact_units"]) == (1, 1, 1, 4)


def test_cosine_uses_norms_and_correct_roles():
    cache = {"q": [1, 0], "v1": [2, 0], "v2": [0, 3], "v3": [-1, 0]}
    assert Cosine(cache).dense("q", {"a": "v1", "b": "v2", "c": "v3"}) == {
        "a": 1,
        "b": 0,
        "c": -1,
    }


def test_cost_keeps_only_one_matching_receipt_per_model():
    row = {
        "model": "Q",
        "request": 1,
        "origin": "fix10",
        "input": 20,
        "output": 5,
        "seconds": 0.5,
        "parsed": 1,
        "first": 1,
    }
    agg = costs([row, row | {"first": 0}, row | {"model": "R"}])
    assert (
        len(agg) == 2
        and agg[0]["positions"] == 2
        and agg[0]["requests"] == 1
        and agg[0]["input"] == 20
    )
    with pytest.raises(ValueError):
        costs([row, row])
    with pytest.raises(ValueError):
        costs([row, row | {"first": 0, "output": 6}])


def test_paired_comparison_refuses_cross_topic_or_incomplete():
    a = {"f1": {"hit": 1}, "f2": {"hit": 0}}
    b = {"f1": {"hit": 0}, "f2": {"hit": 0}}
    stat = comparison(a, b, "hit")
    assert (stat["n"], stat["wins"], stat["losses"], stat["ties"]) == (2, 1, 0, 1)
    with pytest.raises(ValueError):
        comparison(a, {"f1": {"hit": 1}}, "hit")
    with pytest.raises(ValueError):
        comparison(a, b | {"f2": {"hit": 2}}, "hit")
