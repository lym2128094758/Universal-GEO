import pytest

from geo.build_verify.han_counts import compare, mentions
from geo.build_verify.semantic_edit import fresh_prose


@pytest.mark.parametrize(
    "before,after",
    [
        ("检测机械零件是否磨损", "检测机械部件是否磨损"),
        ("这一名词需要解释", "该术语需要解释"),
        ("一次能源转化", "原生能源转化"),
        ("一次性防护用品", "用后即弃的防护用品"),
    ],
)
def test_compounds_are_reviewed_without_claiming_a_numeric_change(before, after):
    check = fresh_prose(before, after, after, 0, len(before))
    assert "CHINESE_COUNT_OR_CLASSIFIER_CHANGED" not in check["guard_findings"]
    assert "AMBIGUOUS_COUNT_OR_COMPOUND" in check["review_flags"]
    assert not check["authorized_for_save"]
    assert check["status"] in {"REVIEW_REQUIRED", "BLOCKED"}


@pytest.mark.parametrize(
    "before,after",
    [
        ("库存为零件", "库存为三件"),
        ("数量：零件", "数量：无"),
        ("机械零件有三件", "机械零件有四件"),
        ("一次性用品有三套", "一次性用品有二套"),
        ("两台设备分别运行三次和五次", "两台设备分别运行五次和三次"),
        ("每月一百零件", "每月一百件"),
        ("两个月检查一次", "两个检查一次"),
    ],
)
def test_explicit_quantities_keep_priority(before, after):
    assert compare(before, after)["count_change"]
    check = fresh_prose(before, after, after, 0, len(before))
    assert check["status"] == "BLOCKED"
    assert "CHINESE_COUNT_OR_CLASSIFIER_CHANGED" in check["guard_findings"]


def test_count_scope_and_surrounding_context():
    text = "机械零件共三件，库存为零件"
    assert [(text[a:b], v, w) for a, b, v, w in mentions(text)] == [
        ("零件", "零件", "零件"),
        ("三件", "三件", None),
        ("零件", "零件", None),
    ]
    assert not any(compare(text, text).values())


def test_same_numeral_order_can_hide_a_subject_swap():
    before = "甲有三件，乙有一件"
    after = "乙有三件，甲有一件"
    assert not compare(before, after)["count_change"]
    result = fresh_prose(before, after, after, 0, len(before))
    assert not result["authorized_for_save"]
    assert "EXPLICIT_COUNT_SUBJECT_CHANGED" in result["guard_findings"]
    assert result["status"] == "BLOCKED"


@pytest.mark.parametrize(
    "before,after,changed",
    [
        ("甲仓共有三件，乙仓共有一件。", "乙仓共有三件，甲仓共有一件。", True),
        ("甲仓：三件；乙仓：一件", "乙仓：三件；甲仓：一件", True),
        ("A区配有两台，B区配有三台", "B区配有两台，A区配有三台", True),
        ("甲有三件，乙有一件", "乙有一件，甲有三件", False),
        ("甲有三件，乙有三件", "乙有三件，甲有三件", False),
        ("甲有三件，甲有一件", "甲有一件，甲有三件", False),
        ("甲有三件，乙有一件", "乙有三件，丙有一件", False),
    ],
)
def test_bind_only_distinct_repeated_subject_sets(before, after, changed):
    assert compare(before, after)["explicit_binding_change"] is changed
