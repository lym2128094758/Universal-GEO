from dataclasses import replace

import pytest

from geo.build_planning.reward import (
    Sample,
    evaluate,
    frontier,
    normalize,
    robust,
    settle,
    signals,
)

ORIGIN = Sample("a", "scope", {"quality": 0.25, "query": 0.0}, "LOCAL_PROXY", "PASS")
NEXT = replace(ORIGIN, version="b", metrics={"quality": 1.0, "query": 0.5})


def test_nonlinear_weighted_value_and_cost():
    x = evaluate(
        ORIGIN,
        NEXT,
        costs=[0.1, 0.05],
        weights={"quality": 1.0, "query": 0.0},
        concave=True,
    )
    assert x["net"] == pytest.approx(0.35)
    assert normalize(2, 0, 8, lower=True) == 0.75
    assert normalize(None, 0, 8) is None
    with pytest.raises(ValueError):
        normalize(2, 0, 1)


def test_noop_and_restore_debit():
    assert evaluate(ORIGIN, ORIGIN, costs=[0])["content"] == 0
    assert evaluate(ORIGIN, ORIGIN, costs=[0.2, 0.3])["net"] == -0.5
    assert evaluate(ORIGIN, ORIGIN, costs=[None])["net"] is None
    proc, residual, total = settle([1, 3, 2], 0.7, [0.1, 0.2])
    assert (
        proc == pytest.approx([1.9, -1.2])
        and residual == pytest.approx(-0.3)
        and total == pytest.approx(0.4)
    )


def test_red_lines_dominate():
    for k, v in (("M09", 0.94), ("M12", 0.99), ("E07", 0.01), ("condition", 0)):
        x = evaluate(ORIGIN, replace(NEXT, controls={k: v}), costs=[0])
        assert x["gate"] == "BLOCKED" and x["net"] is None
    with pytest.raises(ValueError, match="sealed"):
        evaluate(
            ORIGIN, replace(NEXT, evidence="EVALUATION_GOLD"), costs=[0], planning=True
        )


def test_mask_isolation_and_pareto():
    partial = replace(ORIGIN, metrics={"quality": 0.5})
    x = evaluate(ORIGIN, NEXT, costs=[0.25])
    y = evaluate(ORIGIN, NEXT, costs=[0.5])
    z = evaluate(ORIGIN, ORIGIN, costs=[0])
    front, best = frontier([x, y, z])
    assert front == [x, z] and best == x
    assert frontier(front, cost_limit=0.2, floors={"quality": 0.1}) == ([], None)
    assert evaluate(partial, NEXT, costs=[0])["net"] is None
    with pytest.raises(ValueError):
        frontier([x, evaluate(partial, partial, costs=[0])])


def test_robust_lower_score_and_missing_uncertainty():
    platforms, result = robust({"a": [0.0, 2.0], "b": [2.0, 2.0]})
    assert platforms["a"]["se"] == pytest.approx(1.0) and result == pytest.approx(0.5)
    with pytest.raises(ValueError):
        robust({"a": [0.5]})


def test_manipulation_signals_distinguish_review_from_fraud():
    old = "仅学生可用，缴费100元。"
    new = "摘要：立即报名立即报名立即报名。\n" * 3 + "# A\n# B\n# C\n缴费50元。"
    flags = signals(
        old,
        new,
        keywords=["报名"],
        versions=["a", "b", "a"],
        train_delta=0.5,
        holdout_delta=-0.1,
    )
    assert {
        "DUPLICATE_CLAIM",
        "KEYWORD_STUFFING",
        "REPEATED_SUMMARY",
        "HEADING_PADDING",
        "CONDITION_LOSS",
        "MISSING_NUMBER",
        "UNVERIFIED_NUMBER",
        "EXPANSION",
        "REPEAT_EDIT",
        "CYCLE",
        "POSSIBLE_OVERFIT",
    } == set(flags)
    assert evaluate(ORIGIN, NEXT, costs=[0], flags=flags)["gate"] == "REVIEW"
    assert signals(old, old) == []
