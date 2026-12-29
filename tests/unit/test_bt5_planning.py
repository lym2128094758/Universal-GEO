import pytest

from scripts.bt5_planning import assess_step, opportunities


def test_planning_needs_two_eligible_distinct_single_mechanisms():
    first = {"mechanism": "conclusion_lead", "changed": 1, "eligible": 1}
    second = first | {"mechanism": "structured_summary"}
    rows = [
        first,
        first,
        first | {"mechanism": "joint_restructure"},
        second | {"eligible": 0},
        second | {"changed": 0},
    ]
    assert opportunities(rows) == {"conclusion_lead"}
    assert len(opportunities(rows + [second])) == 2


def test_whole_article_gate_cannot_be_skipped(monkeypatch):
    from scripts import bt5_planning as plan

    gate = {
        "state": "HARD_BLOCK",
        "dimensions": {"fact": "CONFLICT"},
        "reviewable": False,
        "reasons": ["E"],
        "authorized_for_save": False,
        "publish": False,
    }
    monkeypatch.setattr(plan.safety, "assess", lambda *args: gate)
    monkeypatch.setattr(plan.edits, "verify_operation", lambda *args: True)
    row = {
        "text": "new",
        "state": "AUTO_PASS",
        "eligible": True,
        "restored": True,
        "reasons": [],
        "authorized_for_save": False,
        "publish": False,
    }
    assert assess_step("original", row, [])["eligible"] == 0
    with pytest.raises(ValueError):
        assess_step("original", row | {"publish": True}, [])
