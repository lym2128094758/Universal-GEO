"""013 frozen outcome, eligibility, closure and cross-batch reuse checks."""

import pytest

from scripts import geo013_audit as audit
from scripts import geo013_check as guard
from scripts import geo013_temporal as fixed
from scripts import geo013_verify as calc


def test_frozen_design_endpoints_and_missing_bounds():
    first = calc.verify("first")
    assert (first["slots"], first["calls"], first["complete"]) == (92, 82, 91)
    assert first["A"]["equal_family"]["gain"] == pytest.approx(2 / 39)
    assert first["A"]["equal_family"]["lower"] == pytest.approx(1 / 21)
    assert first["A"]["equal_family"]["upper"] == pytest.approx(5 / 84)
    assert first["B"]["equal_family"]["gain"] == pytest.approx(-1 / 84)
    assert all(first[arm]["without_R090"] == 0 for arm in "AB")
    assert first["different_span_direct_family_questions"]["B"] == 0
    assert calc.bounds("UNKNOWN", "1") == (-1, 0)
    assert calc.bounds("0", "UNKNOWN") == (-1, 0)
    assert calc.bounds("UNKNOWN", "UNKNOWN") == (-1, 1)


def test_second_batch_and_zero_reinstatement():
    result = calc.verify("second")
    assert (result["slots"], result["calls"], result["complete"]) == (32, 26, 31)
    assert result["A"]["equal_family"]["gain"] == pytest.approx(1 / 12)
    assert result["B"]["equal_family"]["gain"] == pytest.approx(-1 / 7)
    assert result["different_span_direct_family_questions"]["B"] == 2
    assert result["B"]["without_R090"] == "UNKNOWN"
    audit.run()


def test_cache_collision_or_counter_reset_fails():
    rows = [
        r
        for b in ("first", "second")
        for r in calc.read(calc.OUT / (b + "-scores.csv"))
    ]
    assert audit.check_requests(rows)["calls"] == 108
    for field, value in (("reuse", "0"), ("tokens", "-1")):
        change = rows[92].copy()
        change[field] = value
        with pytest.raises(ValueError):
            audit.check_requests(rows[:92] + [change])


def test_source_change_fails_closed():
    rows = calc.read(calc.OUT / "first-scores.csv")
    rows[1]["competition"] = "other"
    with pytest.raises(ValueError, match="fixed sources"):
        calc.derive(rows)


def test_partially_observed_body_does_not_contribute():
    rows = calc.read(calc.OUT / "first-matrix.csv")
    rows = [
        {
            **r,
            **{
                n: float(r[n]) if r[n] != "UNKNOWN" else "UNKNOWN"
                for n in ["gain", "lower", "upper", *calc.AUX]
            },
        }
        for r in rows
        if r["arm"] == "A" and r["body"] == "C705"
    ]
    x = calc.by_family(rows)["R090"]
    assert (
        x["complete_pairs"] == 1
        and x["complete_bodies"] == 0
        and x["gain"] == "UNKNOWN"
    )


def test_temporal_bridge_is_not_a_license_to_split():
    s = "青石馆位于山区。次年正式开通参观线路。"
    g = fixed.enrich(s)
    assert g[1].owner == g[0].owner and g[1].edges == (0,)
    assert guard.closed(g, 0, 0, "A") == "OPEN_EDGE"
    assert (
        fixed.judge(s, "**青石馆位于山区**。次年正式开通参观线路。", 0, 0, "A", "M")
        == "OPEN_RANGE"
    )


@pytest.mark.parametrize(
    "s",
    [
        "青石馆位于西区。南湖馆位于北区。次年正式开通线路。",
        "青石馆简称青馆。白石馆简称青馆。青馆位于西区。",
        "南山是刊名。南山是地名。",
    ],
)
def test_ambiguous_reference_has_no_permission(s):
    g = fixed.enrich(s)
    assert g[-1].status in {"UNKNOWN", "AMBIGUOUS"}
    assert guard.closed(g, 0, len(g) - 1, "P") != "PASS"


def test_bound_emphasis_and_disallowed_changes():
    s = "海云馆位于浦区。"
    t = "**海云馆位于浦区**。"
    assert guard.judge(s, t, 0, 0, "A", "M") == "PASS"
    for bad in (
        t + "另增。",
        t.replace("浦区", "山区"),
        t.replace("海云馆", "海星馆"),
        t.replace("位于", "不在"),
        t.replace("**。", "。**"),
    ):
        assert guard.judge(s, bad, 0, 0, "A", "M") == "INVERSE"
    assert guard.judge(s, t, 0, 0, "I", "M") == "INVERSE"


def test_mismatch_does_not_establish_false_positive():
    c = audit.conflicts()
    assert c["slots"] == 906 and c["distinct"]["family body"] == 691
    assert c["intersections"]["DEPENDENCY & WHOLE_VETO"] == 696
    assert c["slots_with_signal"]["risk_delta"] == 326
    assert c["slots_with_signal"]["conservative"] < c["slots"]
