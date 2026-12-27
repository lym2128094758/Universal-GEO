from geo.studio.rd3_editor import trial
from scripts.rd3_cues399 import classify
from scripts.rd3_selector399 import select


def test_selector_rejects_ambiguous_fragment_and_visible_answer():
    t = "# 说明\n\n## 检测\n\n温控设备在低温条件下的额定功率为十二千瓦。温控设备在常温条件下的额定功率为十千瓦。"
    q = "根据文章，设备“检测”一节关于「温控设备」的功率是多少？"
    r = trial(t, q)
    assert classify(t, r) == "AMBIGUOUS"
    assert select({"text": t, "queries": [q]}, r) == "ALREADY_VISIBLE"
    assert not r["authorized_for_save"]


def test_replay_no_option():
    t = "简短材料。"
    q = "温控设备是否运行？"
    r = trial(t, q)
    assert select({"text": t, "queries": [q]}, r) == "NO_OPTION"
    assert classify(t, r) == "NO_PROOF"
