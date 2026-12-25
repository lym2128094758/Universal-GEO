"""Independent window enumeration for the paired holdout recovery audit."""

from itertools import product

import pytest

from geo.build_lifecycle.drift import THRESHOLDS
from scripts.drift24_eval import CASES, score, simulate, summarize


def test_quiet_spell_followed_by_relapse_and_recensoring():
    censored = score([20, 139], True)
    assert censored["hit_delay"] == 0 and censored["first_quiet"] == 10
    assert censored["relapse"] and censored["right_censored"]
    assert censored["terminal_quiet"] is None
    stable = score([99, 110, 129], True)
    assert stable["hit_delay"] == 79 and stable["first_quiet"] == 10
    assert stable["relapse"] and not stable["right_censored"]
    assert stable["terminal_quiet"] == 40
    assert score([20, 130], True)["terminal_quiet"] is None
    assert score([99, 100], True)["first_quiet"] == 11


def test_miss_and_false_alarm_excluded():
    for row, kind in (
        (score([19, 100], True), "miss"),
        (score([19, 100], False), "clean"),
        (score([20], False), "fp"),
    ):
        assert row["outcome"] == kind
        assert all(
            row[k] is None
            for k in (
                "first_quiet",
                "terminal_quiet",
                "relapse",
                "right_censored",
                "hit_delay",
            )
        )


def test_exhaustive_short_followup_matches_window_enumeration():
    for bits in product((0, 1), repeat=10):
        row = score([0] + [i + 1 for i, x in enumerate(bits) if x], True, 0, 1, 11, 3)
        quiet = [i for i in range(3, 11) if not any(bits[i - 3 : i])]
        stable = [i for i in quiet if not any(bits[i:])]
        assert row["first_quiet"] == (quiet[0] if quiet else None)
        assert row["terminal_quiet"] == (stable[0] if stable else None)
        assert row["right_censored"] == (not stable)
        assert row["relapse"] == (any(bits[quiet[0] :]) if quiet else None)


def test_count_denominators():
    rows = [
        {"effect": 0.5, **score(a, True)}
        for a in ([], [21], [21, 139], [21, 109, 119, 129, 139])
    ]
    m = summarize(rows)
    assert (m["trials"], m["detected"], m["misses"]) == (4, 3, 1)
    assert (m["first"], m["relapsed"], m["terminal"], m["right_censored"]) == (
        2,
        1,
        1,
        2,
    )
    assert m["relapsed_given_first"] == 0.5 and m["terminal_rate"] == 1 / 3
    assert summarize(rows[:1])["terminal_rate"] is None
    control = [{"effect": 0, **score([20], False)}]
    assert summarize(control)["fp_rate"] == 1
    with pytest.raises(ValueError):
        summarize(control + rows)


@pytest.mark.parametrize("bad", [[1, 1], [2, 1], [1.2], [-1], [True], [140]])
def test_reject_malformed_trace(bad):
    with pytest.raises(ValueError):
        score(bad, True)


def test_holdout_design_is_paired():
    rows = list(simulate(1))
    assert len(rows) == 2 * len(CASES) * len(THRESHOLDS)
    for method, threshold in THRESHOLDS.items():
        subset = [r for r in rows if r["method"] == method]
        assert {r["threshold"] for r in subset} == {threshold}
        assert len({r["seed"] for r in subset}) == 2
        for noise in ("normal", "heavy"):
            paired = [r for r in subset if r["noise"] == noise]
            assert {(r["pattern"], r["effect"]) for r in paired} == set(CASES)
            assert len({r["pre_alerts"] for r in paired}) == 1
