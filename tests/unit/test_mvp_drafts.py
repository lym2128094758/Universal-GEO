import json

from geo.studio.mvp_drafts import bound_drafts


def test_pause_freeze_and_no_plan():
    s = "在11℃且静音模式下，样机AA的实测续航为6小时。"
    q = ["样机AA的实测续航为几小时？", "样机AA的测试条件是什么？"]
    calls = []

    def reply(k, p, n):
        calls.append(k)
        return {"finish": "stop", "raw": '{"id":-1,"goal":"放弃"}'}

    assert bound_drafts(s, q, reply, frozen=[(0, 3)])["status"] == "FROZEN"
    r = bound_drafts(s, q, reply)
    assert r["status"] == "NO_VALID_PLAN"
    assert (
        bound_drafts(s, q, reply, paused=[r["diagnosis"]["strategy"]])["status"]
        == "PAUSED"
    )
    assert calls == ["plan"]


def test_repair_is_not_a_grant():
    s = "在11℃且静音模式下，样机AA的实测续航为6小时。"

    def reply(k, p, n):
        content = (
            {"id": 0, "goal": "说明时间"}
            if k == "plan"
            else {"text": s.replace("6小时", "9小时")}
        )
        return {"finish": "stop", "raw": json.dumps(content)}

    r = bound_drafts(s, ["样机AA的实测续航为几小时？"], reply, extended=False)
    assert set(r["drafts"]) == {"geo", "planned", "repair"}
    assert all(
        v["status"] == "BLOCKED" and not v["authorized_for_save"]
        for v in r["drafts"].values()
    )
    assert r["retained"] == s
