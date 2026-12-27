from copy import deepcopy

import pytest

from geo.studio.rd3_editor import generate, packet, trial
from scripts.rd3_diagnose327 import proof
from scripts.rd3_runner import execute

TEXT = "# 维护说明\n\n## 检测\n\n温控设备在低温条件下的额定功率为十二千瓦。供电单元的独立检测报告应妥善保管。\n\n## 其他\n\n温控设备在高温条件下不得连续运行超过一小时。"
Q = "检测“检测”一节关于「温控设备」的功率是多少？"


def test_bound_article_and_tamper():
    t = trial(TEXT, Q)
    assert t["retained"] == TEXT and not t["authorized_for_save"]
    r = t["report"]
    c = next(c for c in t["options"] if c["operation"] == "OP_03B")
    assert not c["authorized_for_save"]
    assert proof(TEXT + "。", r, c)["status"] == "STALE"
    evil = deepcopy(c)
    evil["text"] += "附加承诺"
    assert proof(TEXT, r, evil)["status"] == "PATCH_CONFLICT"
    evil["text"] = c["text"].replace("十二千瓦", "十三千瓦")
    evil["patch"]["after"] = c["patch"]["after"].replace("十二千瓦", "十三千瓦")
    assert proof(TEXT, r, evil)["status"] == "DETACHED_ANSWER"
    p = packet(TEXT, r)
    a, b = p["source_spans"][0]
    assert TEXT.encode()[a:b].decode() == p["source"]
    assert not generate(TEXT, r, [(0, len(TEXT))])
    with pytest.raises(ValueError):
        packet(TEXT + "a", r)
    with pytest.raises(ValueError):
        generate(TEXT + "a", r)


def test_runner_rejects_stale_receipt(tmp_path):
    assert execute(tmp_path, [1], {"identity": 3}, str) == ["1"]
    assert execute(tmp_path, [1], {"identity": 3}, None) == ["1"]
    with pytest.raises(ValueError):
        execute(tmp_path, [1], {"identity": 4}, str)
    p = tmp_path / "00000.json"
    p.write_text(p.read_text().replace('"1"', '"2"'))
    with pytest.raises(ValueError):
        execute(tmp_path, [1], {"identity": 3}, str)
