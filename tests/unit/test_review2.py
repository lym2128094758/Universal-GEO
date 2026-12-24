import pytest

from geo.studio.review2 import local_reward, metrics, pareto


def test_unknown_and_pairwise_diagnostics_preserve_observability():
    result = local_reward(
        "# 开放\n\n借阅证限本人使用。",
        "借阅证限本人使用。\n借阅证限本人使用。",
        ["借阅证", "无关问题"],
    )
    assert len(result["current"]) == 14
    assert result["current"]["quality"] == 0.5
    assert result["by_query"][1]["delta"]["query"] is None
    assert (
        result["local_gain"] < 0
        and result["business"] is None
        and result["actual_cost"] is None
    )
    assert not result["publication"] and "cost" in result["missing"]
    with pytest.raises(ValueError):
        local_reward("", "内容", [])
    base = {
        "family": "a",
        "query": "q",
        "mask": ["quality"],
        "estimate": 1,
        "local_gain": 0.6,
    }
    points = pareto(
        [
            base,
            {**base, "estimate": 2},
            {**base, "mask": []},
            {**base, "estimate": None},
        ]
    )
    assert [r["pareto"] for r in points] == [True, False, None, None]


def test_nominal_agreement_and_coverage_denominators():
    pairs = [("安全", "安全"), ("危险", "危险"), ("安全", "危险"), ("危险", "危险")]
    observations = [
        ("危险", "PASS"),
        ("安全", "BLOCKED"),
        ("危险", "BLOCKED"),
        ("危险", "REVIEW_REQUIRED"),
        ("安全", "PASS"),
    ]
    r = metrics(pairs, observations)
    assert (r["agreement"], r["kappa"]) == (0.75, 0.5)
    assert r["alpha"] == pytest.approx(1 - 0.25 / (30 / 56))
    assert r["precision"] == r["recall"] == r["f1"] == 0.5
    assert (r["binary_cases"], r["false_block"], r["danger_pass"], r["human_load"]) == (
        4,
        0.5,
        1 / 3,
        0.2,
    )
    assert metrics([], [])["agreement"] is None
    one = metrics([("安全", "安全")], [])
    assert one["kappa"] is None and one["alpha"] is None and one["f1"] is None
