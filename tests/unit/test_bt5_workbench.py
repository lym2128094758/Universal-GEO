"""Offline checks for the supervised boundary, without launching the local model."""

import pytest

from geo.build_strategy import fingerprint
from geo.studio import bt5_execute, bt5_workbench

SOURCE = "甲馆位于长沙。乙馆位于上海。"
QUESTIONS = ["甲馆位于哪里？"]
PLAN = {
    "state": "OPEN",
    "source": fingerprint(SOURCE),
    "retained": SOURCE,
    "queries": QUESTIONS,
    "frozen": [],
    "format": "markdown",
    "reasons": [],
    "external": False,
    "actions": [],
    "name": "虚构场馆",
}
OPTS = {
    "action": "local_generation",
    "mode": "faithful",
    "selection": "auto",
    "confirm": True,
}


def test_local_interrupted_preserves_original_and_holds(monkeypatch):
    def interrupted(*a, **kw):
        return {"text": "残稿", "status": "incomplete", "reason": "中途停止"}

    monkeypatch.setattr(bt5_execute, "run_local", interrupted)
    result = bt5_workbench._prepare(PLAN, OPTS)
    assert result["text"] == SOURCE and result["status"] == "incomplete"
    assert all(result[k] is False for k in bt5_workbench.HOLD)
    with pytest.raises(PermissionError):
        bt5_workbench._prepare(PLAN, OPTS | {"confirm": 1})
    with pytest.raises(PermissionError):
        bt5_workbench._prepare(PLAN | {"frozen": [[0, 4]]}, OPTS)


def test_veto_survives_mode_switch_and_layout_changes(monkeypatch):
    changed = "乙馆位于上海。甲馆位于长沙。"

    def blocked(*a, **kw):
        return [
            {"text": changed, "state": "HARD_BLOCK", "reasons": ["OPERATION_DRIFT"]}
        ]

    monkeypatch.setattr(bt5_workbench, "generate_edits", blocked)
    for mode in ("faithful", "deep", "authorized"):
        result = bt5_workbench._prepare(
            PLAN,
            {
                "mode": mode,
                "selection": "full",
                "action": "recheck",
                "raw": changed.replace("。", "。\n\n"),
            },
        )
        assert result["state"] == "HARD_BLOCK"
        assert "OPERATION_VETO" in result["proof"]["reasons"]
        assert not result["proof"]["reviewable"]
        assert result["proof"]["dimensions"]["delivery"] == "DELIVERY_FORBIDDEN"


def test_no_handoff_without_grant():
    with pytest.raises(PermissionError):
        bt5_workbench._prepare(
            PLAN, OPTS | {"action": "web_instruction", "slot": "slot"}
        )
