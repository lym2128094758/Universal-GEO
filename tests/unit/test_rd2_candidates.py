import pytest

from geo.studio.candidate_review import review

TEXT = "甲仓有三件，乙仓有一件。"
Q = ["乙仓有多少件？"]


@pytest.mark.parametrize(
    "prefix",
    [
        "~~~js\nlet x = 2\n~~~\n\n",
        "> 引用文字\n\n",
        "|参数|值|\n|---|---|\n|温度|30℃|\n\n",
    ],
)
def test_readonly_shadow_never_rewrites_protected_neighbor(prefix):
    report = review(prefix + TEXT, "markdown", Q, [])
    assert len(report["candidates"]) == 2
    draft = report["candidates"][1]
    assert draft["text"] == prefix + "乙仓有一件，甲仓有三件。"
    assert draft["evaluation"]["cost"]["kept_path_edit_characters"] > 0
    assert draft["shadow"]["decision"] == "PROVEN_PERMUTATION"
    assert not report["authorized_for_save"] and not report["publication"]
    assert report["retained"] == prefix + TEXT and report["recommended"] == 0


@pytest.mark.parametrize(
    "prefix",
    [
        "~~~python\n",
        "<section>\n\n",
        "按顺序发出。\n\n",
        "免责声明\n\n",
        "之前先后取货。\n\n",
    ],
)
def test_decline_unknown_or_order_sensitive_context(prefix):
    assert len(review(prefix + TEXT, "markdown", Q, [])["candidates"]) == 1


def test_frozen_and_unrelated_section_are_not_alternates():
    assert len(review(TEXT, "markdown", Q, [(1, 2)])["candidates"]) == 1
    assert (
        len(review(TEXT, "markdown", ["“库存”一节乙仓有多少件？"], [])["candidates"])
        == 1
    )


def test_literal_layout_keeps_complete_text():
    body = "城区的运营车辆每日按照各自班次到达松林大道指定停靠站点。乘客可以通过车站显示屏查阅车辆经过的道路和主要站点及下一班车时间。"
    text = "# 手册\n\n## 交通\n\n" + body
    report = review(text, "markdown", ["“交通”一节介绍哪些信息？"], [])
    assert report["candidates"][1]["text"].replace("\n", "") == text.replace("\n", "")
    assert report["candidates"][1]["patch"]["before"] == ""
