"""Public regression tests. No panel, weights or local responses."""

import json

import pytest

from scripts import geo009_run as old
from scripts import geo009_score as score
from scripts import geo010_verify as verify
from scripts.geo010_collect import marked
from scripts.geo010_score import indicators
from scripts.geo010_screen import split_lead


def test_public_replay():
    verify.verify()
    rows = verify.read(verify.OUT / "contrast.csv")
    stats = verify.contrast(rows)
    assert (stats["valid_pp"], stats["strict_pp"]) == (80, 15)
    assert [stats[o + "new_pp"] for o in ("AH", "AE", "BH", "BE")] == [50, 0, 0, -25]
    assert verify.tally(rows, "old_match") == verify.tally(rows, "new_match") == 6


@pytest.mark.parametrize(
    ("key", "value"),
    [("request", "3"), ("old_match", "0"), ("new_strict", "1"), ("new_valid", "0")],
)
def test_reject_drift(key, value):
    rows = verify.read(verify.OUT / "contrast.csv")
    rows[0][key] = value
    with pytest.raises(ValueError):
        verify.contrast(rows)


def test_single_variable():
    parts = {"1": "甲。", "2": "乙。"}
    before, base = old.spec_for("示例", parts)
    after, spec = marked("示例", parts)
    assert before != after
    for i in parts:
        after = after.replace(
            json.dumps("【来源" + i + "】", ensure_ascii=False), json.dumps(i)
        )
    assert before == after
    assert spec | {"input": base["input"]} == base
    with pytest.raises(ValueError):
        marked("示例", {"2": "乙。"})


@pytest.mark.parametrize(
    ("label", "valid", "strict"),
    [
        ("1", 0, 0),
        ("【来源1】", 1, 1),
        ("【来源2】", 1, 0),
        ("【来源3】", 0, 0),
        ("【来源1】猜", 0, 0),
        ("", 0, 0),
    ],
)
def test_no_source_guess(label, valid, strict):
    j = {"parts": {"1": "青城", "2": "青城"}, "target": ["1"]}
    response = {
        "status": "complete",
        "parsed": {"answer": "青城", "quote": "青城", "source": label},
    }

    def reference(t, _):
        return score.metrics(t)[0]

    result = indicators(j, response, ["青城"], reference)
    assert (result["valid"], result["strict"]) == (valid, strict)
    j["parts"]["1"] = "**青**城"
    assert not indicators(j, response, ["青城"], reference)["strict"]


@pytest.mark.parametrize(
    "s",
    [
        "甲说“前句。后句”。",
        "甲（乙】。丙。",
        "甲。因而乙。",
        "如果甲。乙。",
        "甲。",
        "甲。\n乙。",
    ],
)
def test_no_split(s):
    assert split_lead(s, True)[0] is None


def test_boundary():
    s = "甲（又名《乙》）位于东边。丙位于西边。"
    assert split_lead(s)[0] is None
    t, reason = split_lead(s, True)
    assert reason == "PASS" and t.replace("。\n\n", "。", 1) == s
