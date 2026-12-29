import pytest

from scripts.review001_desk import DEMO, ENROLL, explain, preview


def test_transient_uses_real_review_and_never_grants():
    r = preview(*DEMO)
    rows = r["candidates"]
    assert not r["web_slots"]
    assert not any(
        r[k] for k in ("approved", "publish", "training", "authorized_for_save")
    )
    assert {"FOCUS", "MOVE"} <= {x["mechanism"] for x in rows}
    assert len({x["text"] for x in rows}) == len(rows)
    for x in rows:
        assert explain(x)
        assert preview(*DEMO, x["text"])["state"] == x["state"]


def test_manual_recheck_without_generation():
    r = preview(*ENROLL, ENROLL[0].replace("参加过", "通过"))
    assert r["state"] == "HARD_BLOCK" and "报名或资格条件变化" in explain(r)
    assert not r["authorized_for_save"] and not r["publish"]
    assert preview(*ENROLL, ENROLL[0])["state"] == "UNCHANGED"


def test_stop_without_anchor():
    s = "青山学堂开设写作班。每期安排八次课。仅限本期学员参加。"
    q = "青山学堂开设什么课？\n每期多少次课？"
    r = preview(s, q)
    assert r["stopped"] and not r["candidates"]
    with pytest.raises(PermissionError):
        preview(s, q, s + "新增。")


@pytest.mark.parametrize(
    "s,q",
    [
        ("", DEMO[1]),
        ("<b>标题</b>", DEMO[1]),
        ("测" * 12001, DEMO[1]),
        (DEMO[0], "谁？\n谁？"),
        (DEMO[0], "只有一个？"),
    ],
)
def test_invalid_input(s, q):
    with pytest.raises(ValueError):
        preview(s, q)
