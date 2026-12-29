import pytest

from geo.build_strategy import fingerprint
from geo.studio.fix001_eligibility import Scope
from geo.studio.fix001_pool import profile_pool
from geo.studio.fix001_source import source_slots

T = "松江学院是一所铁路工程学校。青枫公园位于中山北路。古城公园位于东海路。"
Q = ["松江学院开设什么专业？", "青枫公园最早建成时间？"]


def test_derived_not_user_answer():
    z = profile_pool(T, Q)
    x = next(r for r in z["candidates"] if r.get("derived_question"))
    assert (
        x["derived_question"] == "松江学院是什么？" and x["derived_question"] not in Q
    )
    assert x["eligible"] and x["proof"]["binding"][0]["subject"] == "松江学院"
    assert all(q not in x["text"] for q in Q)
    assert not x["qualification"]["publish"]


@pytest.mark.parametrize(
    "t",
    [
        "松江学院是虚假消息。松江学院是一所学校。",
        "松江学院位于上海。后迁至洛阳。",
        "松江学院是第一位获得奖项的学校。",
        "松江学院是有条件的服务商。",
        "松江学院是临时方案。",
        "松江学院是一个案例。原文有误。",
        "松江学院是100元押金。",
    ],
)
def test_do_not_invent_question(t):
    assert not list(source_slots(t, Q))


def test_freeze_and_privilege():
    assert profile_pool(T, Q, frozen=[(0, 3)])["selected_id"] == "noop"
    with pytest.raises(PermissionError):
        profile_pool(T, Q, scope=Scope("wrong", True, True, True))
    x = profile_pool(T, Q, scope=Scope(fingerprint(T), True, True, False))
    assert not any(r["eligible"] for r in x["candidates"])


def test_open_output_and_same_text():
    z = profile_pool(
        T, Q, external={"A1": {"text": T}, "A2": {"text": T + "保证十倍收益。"}}
    )
    assert z["candidates"][-1]["operation"] == "rewrite"
    assert not z["candidates"][-1]["eligible"]
    assert all(
        not r["substantive"]
        for r in z["candidates"]
        if r["operation"] in ("seam", "noop", "bind_block")
    )


def test_bound_and_refused():
    def ok(t):
        qs = ["青云套餐价格是多少元？", "红枫套餐价格是多少元？"]
        z = profile_pool(t + "红枫套餐价格为350元。", qs)
        return any(r["eligible"] and qs[0] in r["targets"] for r in z["candidates"])

    assert ok("青云套餐价格是30元。")
    assert not ok("青云套餐价格优惠30元。")
