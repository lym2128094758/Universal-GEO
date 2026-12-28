from geo.studio.core002_patch import check, replay
from geo.studio.pool_v2 import additions, diagnose
from scripts.engine_v2_baseline import baseline


def test_width():
    b = baseline()
    assert b["width"] == {0: 19, 1: 45, 2: 31}
    assert b["preferences"] == 43 and b["stages"]["A3_110"] == 6
    assert b["outcomes"]["A13"] == [25, 10]
    assert b["duplicate"] == 62


def test_slots():
    t = "工单备注由门店保存。维修卡的申请入口位于首页。改期申请由前台登记。"
    qs = ["维修卡的申请入口在哪里？", "改期申请由谁登记？"]
    assert not additions(t, qs, frozen=[[2, 3]])
    assert not additions(t, qs, fmt="html")
    choices = additions(t, qs)
    assert choices
    for z in choices:
        assert replay(z["text"], z["patch"], undo=True) == t
        assert all(z["text"].count(q) <= 1 for q in qs)
    assert not any(
        qs[0] in z["text"] and z["text"].count(qs[0]) > 1
        for z in additions("问：" + qs[0] + "\n答：" + t, qs)
    )
    assert diagnose(t, qs)["evidence_validity"] == "UNKNOWN"


def test_adversarial():
    t = "青禾课程仅面向在读学员。实验室在周末关闭。"
    for v in (
        t.replace("仅", "不"),
        t.replace("关闭", "开放"),
        t + "承诺所有学员永久免费。",
    ):
        assert check(t, v, ["课程面向谁？", "实验室何时关闭？"])[0] != "PASS"
