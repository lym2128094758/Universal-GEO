import pytest

from scripts.rd3_measure361 import arms, exact, visible


def test_unique_and_no_implicit_join():
    pack = [("a", "一 二"), ("b", "二三")]
    assert visible(pack, ["一二", "一二", "三四"]) == 0.5
    assert visible(pack, ["一二三"]) == 0
    with pytest.raises(ValueError):
        visible(pack, [" "])
    assert exact(0, 0) == 1 and exact(0, 6) == 0.03125


def test_no_partial_approval():
    entry = {"operation": "x", "verdict": "PASS", "text": "draft"}
    row = {"options": [entry], "selected": "x", "second": None, "retained": "v1"}
    assert set(arms("v1", row).values()) == {"v1"}
    entry["independent"] = {"status": "SOURCE_EXACT"}
    assert arms("v1", row)["A6"] == "draft"
    assert arms("v1", row)["A8"] == "v1"
