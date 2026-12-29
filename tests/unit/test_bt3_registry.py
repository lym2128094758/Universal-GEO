"""Trusted inputs and independent counterexamples for each component."""

import pytest

from geo.studio.bt3_registry import QUESTIONS, ComponentVerifierRegistry, reading
from geo.studio.engine_v3_guard import spans

CASES = {
    "C01": ("松云套票价格为60元。", ["松云套票价格是多少元？"]),
    "C02": ("东城记录由档案室保管。\n\n西城记录由档案室保管。", []),
    "C03": (
        "松云馆是一座图书馆。明月园是一座公园。",
        ["原文怎样概括「松云馆」、「明月园」？"],
    ),
    "C04": ("松云馆是一座图书馆。", ["文中如何介绍「松云馆」？"]),
    "C05": (
        "东城票价格为80元。西城票价格为60元。",
        ["东城票价格是多少元？", "西城票价格是多少元？"],
    ),
    "C06": (
        "松云馆是一座图书馆。明月园是一座公园。",
        ["文中如何介绍「松云馆」？", "文中如何介绍「明月园」？"],
    ),
    "C07": ("南安馆仅适用登记的老客户。", [QUESTIONS["C07"]]),
    "C08": ("海兴社提供送餐服务。", [QUESTIONS["C08"]]),
    "C09": ("青云电机在轻载下功率为20千瓦。白云电机在满载下功率为30千瓦。", []),
    "C10": ("观景区仅在晴天开放，团体除外。", [QUESTIONS["C10"]]),
    "C11": ("《管理办法》指出申请人须登记。", [QUESTIONS["C11"]]),
    "C12": ("松云图书馆简称松云馆。", ["文中提到「松云图书馆」的什么名称或称呼？"]),
}


@pytest.mark.parametrize("code", CASES)
def test_contracts(code):
    source, qs = CASES[code]
    grants = spans(source)
    ranges = grants[1:] if code == "C02" else grants
    registry = ComponentVerifierRegistry()

    def verify(scope, prompts):
        return registry.inspect(source, code, ranges, prompts, qs, scope)[0]

    assert verify(grants, qs) == "AUTO_PASS"
    assert verify([], qs) == "HARD_BLOCK"
    assert verify(grants, ["未授权的主体是什么？"]) != "AUTO_PASS"
    registry.disable(code)
    assert verify(grants, qs) == "REVIEW_REQUIRED"


def test_premise_and_time():
    assert reading("该村是一个公园。") is None
    assert reading("传言这是一座公园。") is None
    reg = ComponentVerifierRegistry()
    source = "红湾价格为80元。老方案仍有效。"
    qs = ["红湾价格是多少元？"]
    assert (
        reg.inspect(source, "C01", spans(source)[:1], qs, qs, spans(source))[0]
        != "AUTO_PASS"
    )
