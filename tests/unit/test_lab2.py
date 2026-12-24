from copy import deepcopy
from datetime import UTC, datetime

import pytest

from geo.studio.lab2_design import Study, execute_study, freeze
from geo.studio.lab2_learning import qualification


def test_factor_contrasts_resumption_and_corrupt_checkpoint():
    arms = Study(design="全因子").expand()
    assert len({(a["split"], a["budget"], a["reranker"]) for a in arms}) == 8
    assert [a["id"] for a in Study(design="部分因子").expand()] == list("ABCD")
    with pytest.raises(ValueError):
        Study(design="全因子", arms=["A", "B"]).expand()
    with pytest.raises(ValueError):
        Study(design="模型对照", challenger="bm25").expand()
    with pytest.raises(ValueError):
        freeze(None, "test", {})
    j = {
        "payload": freeze(None, "test", {"preregister": True, "primary": "tokens"}),
        "space": "test",
    }
    assert j["payload"]["protocol"]["primary"] == ["tokens"]

    def interrupt(snapshot):
        j["checkpoint"] = deepcopy(snapshot)
        if snapshot["done"] == 3:
            raise InterruptedError

    with pytest.raises(InterruptedError):
        execute_study(None, j, interrupt)
    completed = execute_study(None, j, lambda p: None)
    assert completed["done"] == 16 and completed["summary"]["metric"] == "tokens"
    assert completed["summary"]["arms"]["A"]["n"] == 4
    assert completed["rows"][0]["retrieved"]
    assert (
        completed["rows"]
        == execute_study(None, dict(j, checkpoint=None), lambda p: None)["rows"]
    )
    j["checkpoint"]["rows"][0]["tokens"] = 1000000
    with pytest.raises(ValueError, match="断点"):
        execute_study(None, j, lambda p: None)


def test_feedback_excludes_future_unverified_and_missing_outcomes():
    now = datetime(2026, 6, 3, tzinfo=UTC)
    event = {
        "decision_time": "2026-06-01T00:00:00Z",
        "feedback_time": "2026-06-02T00:00:00Z",
        "features_at": "2026-06-01T00:00:01Z",
        "propensity": None,
        "actual": None,
        "verdict": "BLOCKED",
        "authorized": False,
    }
    report = qualification(event, now)
    assert {"CONSENT", "OUTCOME", "FUTURE", "VERIFICATION"} <= set(report["screen"])
    assert "NO_PROPENSITY" in report["causal_screen"] and event["propensity"] is None
    assert not report["training"] and report["business_settlement"] is None
