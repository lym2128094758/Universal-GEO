"""Answers require the right participant, event, time, polarity and complete authorization."""

from copy import deepcopy

import pytest

from geo.studio.bt3_binding import analyze
from geo.studio.bt3_facts import build
from geo.studio.engine_v3_guard import spans


def bind(text, q, granted=True):
    graph = build(text, "sample", authorized_spans=spans(text) if granted else ())
    return analyze(text, [q], graph)[0]


@pytest.mark.parametrize(
    ("text", "q"),
    [
        ("甲区展馆价格为80元。", "乙区展馆价格是多少元？"),
        ("东岸书社于1990年设立。", "东岸书社何时关闭？"),
        ("东岸书社于1990年设立。", "东岸书社于2003年设立吗？"),
        ("东岸书社仅在周末提供借阅服务。", "东岸书社每天提供借阅服务吗？"),
        ("据林报，东山馆位于西岸。", "东山馆在哪里？"),
        ("东山馆不提供免费服务。", "东山馆提供哪些服务？"),
        ("青云市位于东岸。", "青云市有哪些学校？"),
        ("青云市的安全问题尚未解决。", "青云市在哪里？"),
        ("西风馆提供自习服务。该服务仅供教师使用。", "西风馆提供哪些服务？"),
        ("凉园于2010年7月32日成立。", "凉园何时成立？"),
        ("主要分布于沿海地区。", "主要在哪里？"),
        ("晨光馆提供借阅。以上为错误示例。", "晨光馆提供哪些服务？"),
        ("早期水运采用帆船。", "早期水运提供哪些服务？"),
    ],
)
def test_reject_bad_premises(text, q):
    assert not bind(text, q)["complete_proof"]


def test_fully_authorized_combined_evidence():
    text = "松林书社于1988年成立。\n\n松林书社位于东岸。"
    row = bind(text, "松林书社何时成立以及在哪里？")
    assert row["complete_proof"] and row["spans"] == tuple(spans(text))
    assert row["multi_intent"] and row["evidence_distance"] == 2
    assert not bind(text, "松林书社何时成立以及在哪里？", False)["complete_proof"]
    assert not bind(text, "松林书社何时成立以及为何搬迁？")["complete_proof"]


def test_unambiguous_exact_date_and_visible_definition():
    text = "青海书社成立于2003年。"
    row = bind(text, "青海书社何时成立？")
    assert row["complete_proof"] and row["reason"] == "CLOSED_RELATION"
    assert bind(text, "青海书社何时成立？", False)["status"] == "authorization_required"
    assert bind("晨光票价格为80元。", "晨光票价格是多少元？")["complete_proof"]
    assert bind(
        "临时编号是设备入库时分配的识别码。签收后将由正式编号取代。", "临时编号的定义？"
    )["complete_proof"]
    assert not bind("临时编号是入库标识。上述定义已撤销。", "临时编号的定义？")[
        "complete_proof"
    ]


def test_table_and_note_are_one_unresolved_scope():
    text = "|型号|功率|\n|---|---|\n|青山机|20千瓦|\n注：仅限慢速。"
    row = bind(text, "青山机的功率是多少？")
    assert (
        len(row["spans"]) == 3
        and row["context_dependency"]
        and not row["complete_proof"]
    )


def test_graph_substitution_is_rejected():
    text = "松林书社位于东岸。"
    g = build(text, "a", authorized_spans=spans(text))
    for field, value in (
        ("subject", "别家书社"),
        ("object", "西岸"),
        ("supports", [(1, 6)]),
    ):
        copy = deepcopy(g)
        copy["facts"][0][field] = value
        with pytest.raises(ValueError):
            analyze(text, ["松林书社在哪里？"], copy)
    with pytest.raises(ValueError):
        analyze(text + "更正。", ["松林书社在哪里？"], g)


def test_no_unproven_clause_can_deny_another_owner():
    assert bind("松林书社位于东岸。南山书社位于西岸。", "松林书社在哪里？")[
        "complete_proof"
    ]
    assert (
        bind("松林书社位于东岸。松林书社位于西岸。", "松林书社在哪里？")["status"]
        == "conflict"
    )
    assert not bind("松林书社位于北岸。此前资料有误。", "松林书社在哪里？")[
        "complete_proof"
    ]


def test_reversed_class_direction():
    text = "单轨车是城市轨道交通的一种形式。"
    row = bind(text, "单轨车是什么的一种类型？")
    assert row["complete_proof"]
    assert not bind(text, "城市轨道交通是什么的一种类型？")["complete_proof"]
    assert not bind("单轨车不是城市轨道交通的一种形式。", "单轨车是什么的一种类型？")[
        "complete_proof"
    ]
