"""A frozen fixture exposes the distinction between an instance and its operation."""

from unittest.mock import patch

import pytest

from geo.studio.fix001_select import select


def candidate(identity, operation, body, *, eligible=True):
    return {
        "id": identity,
        "operation": operation,
        "strategy": 18 if operation == "noop" else 3,
        "text": body,
        "eligible": eligible,
        "qualification": {"recommend": eligible, "level": 3 if eligible else 1},
        "proof": {"state": "AUTO_PASS" if eligible else "REVIEW_REQUIRED"},
        "wp13": eligible,
        "gate": "PASS" if eligible else "REVIEW",
        "scores": [0.0, 0.0],
        "search": [
            {"engines": [{"score": 0.0, "coverage": True}] * 2} for _ in range(2)
        ],
        "ranges": [],
        "cost": 0.2 if operation != "noop" else 0.0,
        "substantive": operation == "E06",
        "risk": "AUTO_PASS" if eligible else "REVIEW_REQUIRED",
    }


def preview():
    original = "设备支持本地运行。"
    return {
        "original": original,
        "questions": ["设备如何运行？", "可以离线运行吗？"],
        "candidates": [
            candidate("noop", "noop", original),
            candidate("E06", "E06", "另一份未确认答案。", eligible=False),
            candidate("source-132", "E06", "设备如何运行？设备支持本地运行。"),
        ],
    }


def test_frozen_selector_compares_instance_id_instead_of_operation():
    with patch("geo.studio.fix001_select.predict") as predict:
        predict.side_effect = lambda _t, _q, _v, op: {
            "state": "SHADOW",
            "rank": 1 if op == "E06" else 0,
        }
        chosen, _ = select(preview())
    assert chosen["common_fixed"] == "noop"
    assert chosen["B9"] == "source-132"
    assert [call.args[-1] for call in predict.call_args_list] == ["A0", "E06"]


def test_erratum_uses_operation_without_inheriting_id_or_gate():
    from scripts.bt2_identity import corrected_fixed

    p = preview()
    assert corrected_fixed(p)["id"] == "source-132"
    p["candidates"][2]["id"] = "bound-0"
    assert corrected_fixed(p)["id"] == "bound-0"
    p["candidates"][2]["operation"] = "joint"
    p["candidates"][2]["id"] = "E06"
    assert corrected_fixed(p)["id"] == "noop"


@pytest.mark.parametrize(
    "field,value", [("gate", "BLOCK"), ("wp13", False), ("eligible", False)]
)
def test_erratum_cannot_upgrade_ineligible_candidate(field, value):
    from scripts.bt2_identity import corrected_fixed

    p = preview()
    p["candidates"][2][field] = value
    assert corrected_fixed(p)["id"] == "noop"


def test_duplicate_text_does_not_create_a_second_identity():
    from scripts.bt2_identity import corrected_fixed

    p = preview()
    r = p["candidates"][2]
    p["candidates"].insert(2, r | {"id": "layout-10", "operation": "seam"})
    assert corrected_fixed(p)["id"] == "noop"
