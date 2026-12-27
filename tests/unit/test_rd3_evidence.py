from geo.studio.rd3_evidence import analyze
from scripts.rd3_sources317 import probes

BODY = "# 手册\n\n## 条件\n\n温控设备在低温条件下的额定功率为十二千瓦。\n\n## 其他\n\n温控设备在高温条件下不得连续运行超过一小时。"
Q = "检测“条件”一节关于「温控设备」的功率是多少？"


def test_scope_and_offsets_only():
    a = analyze(BODY, Q)
    assert a["signals"] and not a["authorized_for_save"]
    for unit in a["units"]:
        x, y = unit["bytes"]
        assert BODY.encode()[x:y].decode() == unit["text"]
        assert "高温" not in unit["text"]
        assert unit["external_confirmation"] is None
    assert not analyze(BODY, Q, [(0, len(BODY))])["units"]
    assert not analyze(BODY, Q.replace("条件", "无对应"))["signals"]


def test_probe_source_reconstruction():
    t = BODY + "\n\n" + "旅行服务窗口每月定期公布各片区的服务时间与办理要求。" * 5
    questions = probes("旅行", t)
    assert questions
    for row in questions:
        a, b = row["source_span"]
        assert t[a:b] == row["fact"] and row["origin"] == "BODY_TEMPLATE"
