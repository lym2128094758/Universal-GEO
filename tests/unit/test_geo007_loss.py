"""Public, synthetic and corruption tests for loss receipts. No panel access."""

import csv
import re
from collections import Counter

import pytest

from scripts import geo007_loss as audit


def tables():
    return audit.rows("loss_funnel.csv"), audit.rows("loss_offers.csv")


def test_independent_census_and_overlap():
    summary = audit.check()
    f, d = tables()
    new = [r for r in d if r["route"] == "RESEARCH"]
    prior = [r for r in d if r["route"] == "RECHECK"]
    assert len(new) == 45 and len(prior) == 12 and len(f) == 160
    assert len({(r["family"], r["body"]) for r in new}) == 44
    assert sum(r["lead"] == r["index"] == "0" for r in f) == 142
    assert [r["family"] for r in f if int(r["lead"]) and int(r["index"])] == [
        "R117",
        "R144",
    ]
    assert [
        (r["family"], r["ordinal"], r["whole"]) for r in new if "|" not in r["gates"]
    ] == [("R048", "5", "DEPENDENT")]
    assert Counter(r["binding"] for r in prior) == {
        "BOUND": 1,
        "NO_PATTERN": 4,
        "NO_QUERY_ALIGNMENT": 6,
        "BELOW_LONG_MINIMUM": 1,
    }
    assert sum("BLOCK" in r["whole"].split("|") for r in new) == 21
    assert sum("DEPENDENT" in r["whole"].split("|") for r in new) == 31
    assert sum(r["whole"] != "NONE" for r in new) == 39
    assert sum(int(r["charge"]) > int(r["ratio_cap"]) for r in new) == 33
    assert sum(int(r["charge"]) > 120 for r in new) == 10
    assert summary["new"]["overlap"]["prior_reasons"] == {
        "EDIT_BUDGET": 20,
        "WHOLE_DOCUMENT_VETO": 18,
        "OPERATION_VETO": 10,
    }
    assert summary["new"]["prior_unique_rows"] == 10
    assert (summary["cross_pairs"], summary["cross_distinct_bodies"]) == (6, 4)


def test_public_columns_are_enum_or_numeric_only():
    for name in ("loss_offers.csv", "loss_cross.csv", "loss_funnel.csv"):
        with (audit.OUT / name).open(encoding="utf8", newline="") as stream:
            for r in csv.DictReader(stream):
                for x in r.values():
                    assert re.fullmatch("[A-Za-z0-9_|:]+", x)
                    assert not re.search("[0-9a-fA-F]{32}", x)
    assert audit.codes(x for x in ["EDIT_BUDGET", "EDIT_BUDGET"]) == "EDIT_BUDGET"
    with pytest.raises(ValueError):
        audit.codes(["unknown free text"])


@pytest.mark.parametrize(
    ("change", "field", "value"),
    [
        ("funnel", "shape", "-1"),
        ("funnel", "index", "19"),
        ("funnel", "lead_loss", "INVENTED"),
        ("offer", "ordinal", "-1"),
        ("offer", "source_chars", "0"),
        ("offer", "whole_notes", "RAW"),
        ("offer", "gate_count", "0"),
        ("offer", "prior_ordinals", "-1"),
        ("offer", "used_bp", "99999"),
        ("offer", "limit", "99"),
        ("offer", "charge", "123"),
        ("offer", "gates", "NONE"),
    ],
)
def test_mismatched_projection_fails(change, field, value):
    f, d = tables()
    (d if change == "offer" else f)[0][field] = value
    with pytest.raises(ValueError):
        audit.public(f, d)


def test_prior_and_offer_removal_detected():
    f, d = tables()
    with pytest.raises(ValueError):
        audit.public(f, d[:-1])
    affected = next(x for x in d if x["prior_ordinals"] != "NONE")
    affected["prior_reasons"] = "NONE"
    with pytest.raises(ValueError):
        audit.public(f, d)


def test_independent_move_match_and_budget_boundary():
    a, b = "雪山路位于晨湖市。", "银杉桥位于清风市。"
    for sep in ("", "\n\n"):
        assert audit.legacy_span(a + b, b + sep + a) == (len(a), len(a + b))
    with pytest.raises(ValueError):
        audit.legacy_span(a + b, b + a + "改。")
    assert audit.budget(240, 12, 6, "STR_CORE_0009")["budget_flags"] == "NONE"
    assert (
        audit.budget(240, 13, 7, "STR_CORE_0009")["budget_flags"] == "PARAGRAPHS|RATIO"
    )
    assert audit.budget(2000, 121, 2, "STR_CORE_0001")["budget_flags"] == "ABSOLUTE"
