import pytest

from geo.experiments.paired_research import (
    Pair,
    PrePeriod,
    adjust_with_independent_preperiod,
    adjusted_pvalues,
    report,
    sign_test,
)


def test_repeats_remain_in_family_and_fallback_is_an_assigned_outcome():
    rows = [
        Pair("a", str(i), 0, 1, 1, "VERIFIED_EDIT", candidate_control=0.25)
        for i in range(12)
    ] + [
        Pair("b", "q", 0, 0, outcome="FALLBACK"),
        Pair("c", "q", None, None, outcome="MISSING"),
    ]
    result = report(rows, seed=124, strata=False)
    assert result["assigned"]["mean"] == 0.5
    assert result["assigned"]["families"] == 2
    assert result["assigned"]["missing_comparisons"] == 1
    assert result["verified_edit"]["families"] == 1
    assert result["verified_edit"]["mean"] == 0.75
    assert result["verified_edit"]["p"] is None
    assert result["ceiling"]["mean"] is None


def test_zero_variance_and_no_discordance_are_visible():
    result = report([Pair("a", "q", 1, 1), Pair("b", "q", 1, 1)], seed=124)
    assert result["assigned"]["p"] is None
    assert result["assigned"]["status"] == "ZERO_VARIANCE"
    assert result["assigned"]["sign"]["p"] is None
    assert adjusted_pvalues({"primary": result["assigned"]}) == {}
    assert sign_test([1] * 6)["p"] == 0.03125


def test_dev_covariate_is_fitted_once_and_rejects_family_leakage():
    dev = {"a": (0, 0), "b": (0, 0.25), "c": (0, 0.5)}
    prior = PrePeriod("independent_preperiod", {"a": 0, "b": 0.25, "c": 0.5})
    test = {"d": (0, 0), "e": (0, 0.5)}
    test_prior = PrePeriod("independent_preperiod", {"d": 0, "e": 0.5})
    fit = adjust_with_independent_preperiod(dev, prior, test, test_prior, seed=124)
    assert fit["theta_dev"] == pytest.approx(1)
    assert fit["adjusted"]["mean"] == pytest.approx(0.25)
    assert fit["adjusted"]["p"] is None
    with pytest.raises(ValueError, match="disjoint"):
        adjust_with_independent_preperiod(dev, prior, dev, prior, seed=124)
