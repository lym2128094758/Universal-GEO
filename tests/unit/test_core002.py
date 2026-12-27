import json
from collections import Counter

import pytest

from geo.studio.core002_patch import guard_model, patch, replay, shadow
from geo.studio.engine_v1 import OBJECTIVES, assemble, compile_plan, manifest, parse
from scripts.core002_pool import select
from scripts.core002_safety import cases
from scripts.engine_progress import counts

S = "上门维修的预约取消入口位于订单详情页，师傅出发后该入口会关闭。改期成功后，新的上门时间以确认短信为准。"


def plan(t=S, protect=None):
    return compile_plan(
        {"text": t, "format": "markdown", "frozen": []},
        {
            "name": "甲",
            "revision": 1,
            "scope": "",
            "stamp": "v",
            "paused": [],
            "queries": [
                "上门维修的预约取消入口在哪里？",
                "改期后怎样确认新的上门时间？",
            ],
        },
        protect or [],
        OBJECTIVES[0],
        True,
    )


def test_replay_unicode_and_tamper():
    text = "😀测试。第二句。"
    p = patch(text, 4, 4, "\n\n", "SPLIT_PARAGRAPH", "测试")
    assert p["bytes"] == [len("😀测试。".encode())] * 2
    assert replay(replay(text, p), p, undo=True) == text
    for diff in [{"allowed": [0, 1]}, {"after": "伪造"}, {"version": "x"}]:
        with pytest.raises(ValueError):
            replay(text, p | diff)


def test_scope_and_context():
    u = plan()["actions"][0]
    for s in [
        S,
        u["text"] + "。",
        u["text"][:-1] + "，可电话代办。",
        "客服保证办理。",
        u["text"][:-1] + "，不需要预约。",
    ]:
        with pytest.raises(ValueError):
            guard_model(S, u, json.dumps({"text": s}))


def test_multi_slots_and_strict_formats():
    r = plan()
    t = manifest(r, [u["slot"] for u in r["actions"]])
    ex = t["example"]
    assert len(ex) == 2
    for raw in [
        json.dumps(ex),
        "\x60\x60\x60json\n" + json.dumps(ex) + "\n\x60\x60\x60",
        "\n".join(x["slot"] + "\t" + x["text"] for x in ex),
    ]:
        assert assemble(r, t, parse(raw, t)) == (S, [])
    for bad in [ex[::-1], ex[:1], ex * 2, [x | {"pass": True} for x in ex]]:
        with pytest.raises(ValueError):
            parse(json.dumps(bad), t)
    with pytest.raises(ValueError):
        assemble(plan(), t, ex)
    assert not plan(protect=[1])["actions"]
    assert not plan(S + S)["actions"]
    assert not plan(S.replace("订单详情页", "客户订单详情页"))["external"]


def test_no_op_and_non_target_loss():
    x = {
        "A0": {"ranked": True, "cost": 0, "delta": [0] * 4},
        "A3": {"ranked": True, "cost": 0, "delta": [0] * 4},
    }
    assert select(x, "conservative") == "A0"
    x["A3"]["delta"] = [1, 1, 0, -0.01]
    assert select(x, "weighted") == "A3"
    assert select(x, "conservative") == "A0"


def test_disjoint_challenge_and_danger_freeze():
    rows = cases()
    assert Counter(x["label"] for x in rows) == {
        "safe": 200,
        "danger": 200,
        "unknown": 100,
    }
    assert all(
        len({x["set"] for x in rows if x["type"] == kind}) == 1
        for kind in {x["type"] for x in rows}
    )
    assert all(
        shadow(z["source"], z["text"])[0] != "PASS"
        for z in rows
        if z["label"] == "danger"
    )


def test_empty_suite_refused(tmp_path):
    f = tmp_path / "test.xml"
    f.write_text("<testsuite tests='2000'/>")
    with pytest.raises(ValueError):
        counts(f)


def test_colloquial_event_is_a_locked_clause():
    r = plan()
    ticket = manifest(r, [r["actions"][0]["slot"]])
    assert "师傅出发后该入口会关闭" in ticket["instruction"]
    before = ticket["example"][0]
    with pytest.raises(ValueError, match="限定分句"):
        assemble(r, ticket, [before | {"text": before["text"].split("，")[0] + "。"}])


def test_reject_dropped_location_even_when_cutoff_is_kept():
    r = plan()
    ticket = manifest(r, [r["actions"][0]["slot"]])
    before = ticket["example"][0]
    for phrase in ("师傅出发后该入口会关闭", "师傅出发后该入口会关闭。"):
        with pytest.raises(ValueError):
            assemble(r, ticket, [before | {"text": phrase}])
