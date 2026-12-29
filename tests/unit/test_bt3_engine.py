from unittest.mock import patch

import pytest

from geo.studio import bt3_engine
from geo.studio.core002_patch import replay

SOURCE = "紫山是一座山峰。南城是古代城市。青河博物馆位于西城大厅。"
QUESTIONS = ["紫山是什么？", "南城是什么？"]


def test_natural_program_is_reversible_and_audits_failed_attempts():
    d = bt3_engine.preview(SOURCE, QUESTIONS)
    edits = [
        r
        for r in d["candidates"]
        if r["operation"].startswith("bt3-") and r["rankable"]
    ]
    assert len(edits) >= 2
    for r in edits:
        assert replay(r["text"], r["proof"]["stack"][0]["patch"], undo=True) == SOURCE
        assert not r["qualification"]["publish"]
    with patch.object(bt3_engine, "assemble", side_effect=ValueError("invalid edit")):
        z = bt3_engine.preview(SOURCE, QUESTIONS)
        assert z["attempts"] and all(
            r["reason"] == "ValueError: invalid edit" for r in z["attempts"]
        )


def test_combined_program_and_frozen_denial():
    d = bt3_engine.preview(SOURCE, QUESTIONS)
    keys = [
        e["id"] for e in d["components"] if "-V" in e["id"] and e["component"] == "C04"
    ]
    z = bt3_engine.preview(SOURCE, QUESTIONS, components=keys[:2])
    r = next(x for x in z["candidates"] if x["operation"] == "bt3-COMPOSE")
    assert len(r["proof"]["rules"]) == 2
    with pytest.raises(PermissionError):
        bt3_engine.preview(SOURCE, QUESTIONS, components=keys[:2], frozen=[(0, 1)])


@pytest.mark.parametrize(
    "warning",
    ["该说法未经证实。", "以上为历史旧址。", "前句是错误命题。", "上句仅属猜测。"],
)
def test_legacy_and_new_qa_share_retraction_veto(warning):
    z = bt3_engine.preview("云泽馆位于城南大厅。" + warning, ["云泽馆在哪里？"])
    assert z["rankable"] == ["noop"]
    assert not any(r["qualification"]["draft"] for r in z["candidates"])
