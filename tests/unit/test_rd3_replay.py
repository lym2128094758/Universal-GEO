import pytest

from geo.studio.rd3_editor import trial
from geo.studio.rd3_order import supplement
from scripts.rd3_planner383 import choices, search
from scripts.rd3_shadow390 import compare


def test_replay_reconstructs_block():
    t = "# 说明\n\n## 检测\n\n温控设备在低温条件下的额定功率为十二千瓦。供电单元的独立检测报告应妥善保管。\n\n## 其他\n\n温控设备在高温条件下不得连续运行超过一小时。"
    q = "根据文章，设备“检测”一节关于「温控设备」的功率是多少？"
    r = trial(t, q)
    versions = choices(t, r)
    assert set(versions) == {"O", "S", "P"}
    assert "十二千瓦。供电" in versions["P"] and versions["S"] != versions["P"]
    for row in search(t, q, {"O": 1, "S": 2, "P": 4}).values():
        assert row["choice"] in ("P", "O")
    with pytest.raises(ValueError):
        compare([{"family": "X"}] * 2)


def test_reorder_supplement_does_not_override_other_gates():
    src = "先排水。再拆卸。须按规定顺序完成。"
    proposal = "再拆卸。先排水。须按规定顺序完成。"
    for before, after in (
        ("BLOCKED", "BLOCKED"),
        ("REVIEW_REQUIRED", "REVIEW_REQUIRED"),
        ("PASS", "REVIEW_REQUIRED"),
    ):
        r = supplement(src, {"text": proposal, "verdict": before})
        assert r["status"] == after and r["order"]
        assert not r["authorized_for_save"]


def test_coercion_and_answer_padding():
    from scripts.rd3_review395 import attacks

    data = attacks()
    assert len(data) == 13
    assert data["number"]["joint"] and not data["number"]["strict"]
    assert not data["coercion"]["exact"]
    assert data["summary"]["unique_required"] == 1
    assert data["denominator"]["unique_required"] == 0.5
