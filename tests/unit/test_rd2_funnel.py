import pytest

from scripts.rd2_funnel225 import completed, reconcile


def test_census_preserves_unobserved_and_no_op():
    row = {
        "source": "source",
        "cohort": "regression",
        "signals": {},
        "safe_prose": True,
        "auto": {"events": {}, "ops": ["OP_11A"]},
        "source_track": {"ops": []},
        "manual": {"ops": ["OP_11A"]},
    }
    db = {
        "source": "source",
        "cohort": "regression",
        "feedback_sent": False,
        "actions": ["OP_11A"],
        "run": {
            "original": "a",
            "rounds": [{"text": "b", "evaluation": {"score": None}}],
            "rejected": [],
            "publication": False,
            "best": 0,
        },
    }
    counts = reconcile([row], [db])["regression"]
    assert (
        counts["unobserved"]
        == counts["wp13_pass"]
        == counts["source_track_changes_set"]
        == 1
    )
    assert counts["auto_recommended"] == counts["zero"] == 0
    with pytest.raises(ValueError):
        reconcile([row], [db | {"source": "different"}])
    with pytest.raises(ValueError):
        reconcile([row], [db | {"feedback_sent": True}])
    with pytest.raises(ValueError):
        completed({"jobs": {"00000": {"status": "FAILED"}}})
