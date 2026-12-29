from unittest.mock import patch

import pytest

from geo.studio import bt2_engine
from scripts.bt3_audit import inspect
from scripts.bt3_audit_sample import panels

ARTICLE = {
    "id": "sample",
    "text": "青山公园位于北馆二楼。春云套票价格为20元。",
    "questions": ["青山公园在哪里？", "春云套票价格是多少元？"],
}


def test_bt002_default_branch_is_distinct_from_approved_duplicate():
    rows, meta = inspect(ARTICLE)
    assert meta["attempted"] == meta["planned"] == len(rows)
    summary = next(r for r in rows if r["component"] == "C03")
    assert summary["default_branch"] and not summary["rankable"]
    assert summary["operation_proof"] == "NO_CHECK"
    assert summary["original_claims_repeated"]
    duplicates = [r for r in rows if r["suppressed_before_pack"]]
    assert duplicates and all(
        r["eligible_twins"] and not r["retained"] for r in duplicates
    )
    combo = next(r for r in rows if "|" in r["component"])
    assert combo["operation"] == "bt2-C01" and combo["mode"] == "qa|qa"


def test_bt002_swallowed_failure_is_visible_in_attempt_ledger():
    with patch.object(bt2_engine, "assemble", side_effect=ValueError("proof failure")):
        rows, meta = inspect(ARTICLE)
    assert rows and all(r["error"] == "ValueError: proof failure" for r in rows)
    assert not meta["retained_components"]


def test_historical_census_is_disjoint_visible_only_and_duplicate_safe():
    docs = [
        dict(
            ARTICLE, id=f"F{n:03}", text=f"可见原文{n}", sector="示例", extra="excluded"
        )
        for n in range(1, 201)
    ]
    p = panels(docs)
    assert p["dev48"][-1]["id"] == "F048"
    assert len(p["review152"]) == 152
    assert p["review152"][0]["id"] == "F049"
    assert not any("extra" in x for x in p["review152"])
    docs[48]["text"] = " " + docs[0]["text"]
    with pytest.raises(ValueError, match="duplicate"):
        panels(docs)


def test_studio_audit_stays_on_historical_engine():
    from scripts.bt3_audit import trace

    body, calls = trace(ARTICLE, studio=True)
    assert calls and body["selector_version"].startswith("V4-BT002")
