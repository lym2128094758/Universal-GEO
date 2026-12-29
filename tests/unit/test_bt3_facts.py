"""Relation boundaries and authorization integrity, separate from query matching."""

import pytest

from geo.studio.bt3_facts import build, number
from geo.studio.engine_v3_guard import spans

CASES = {
    "identity": "李林担任研究员。",
    "achievement": "李林获得奖章。",
    "time": "李林出生于二〇〇一年。",
    "location": "冬季展会在清泉山举行。",
    "participant": "松风学校承办展会。",
    "service": "松风学校提供住宿。",
    "attribute": "青云系列采用金属外壳。",
    "definition": "彩虹是光学现象。",
    "alias": "松风学校简称松校。",
    "part": "仪器由主机和探头组成。",
    "member": "石英属于矿物。",
    "cause": "停电导致停工。",
    "procedure": "安装步骤为先通电再调试。",
    "condition": "如果连续下雨，运动会延期。",
    "audience": "讲座适用于学生。",
    "state": "松风学校曾为书院。",
    "comparison": "甲峰高于乙峰。",
    "limitation": "该仪器不支持远程控制。",
    "attribution": "气象台指出风力减弱。",
    "statistic": "在三百名受访者中，青年占40%。",
    "price": "甲类套餐价格为九十元。",
    "parameter": "探测仪功率为两千瓦。",
}


@pytest.mark.parametrize("kind", CASES)
def test_types(kind):
    text = CASES[kind]
    graph = build(text, "a", authorized_spans=spans(text))
    fact = next(f for f in graph["facts"] if f["predicate"] == kind)
    assert (
        fact["authorization"]
        and text[slice(*fact["source_span"])] == fact["evidence"] == text
    )
    if kind == "statistic":
        assert fact["scope"] and "40" in fact["value"]
    if kind == "attribution":
        assert fact["attribution"] == "气象台" and "reported" in fact["modality"]
    if kind == "time":
        assert fact["time"] == ["2001年"]


def test_modalities_preserved_and_implicit_not_proven():
    signals = {
        "已经": "completed",
        "预计": "forecast",
        "可能": "possible",
        "计划": "planned",
        "建议": "suggested",
        "禁止": "prohibited",
        "部分": "partial",
        "普遍": "general",
        "声称": "reported",
        "确认": "confirmed_in_source",
    }
    for word, mode in signals.items():
        row = build(f"中心{word}提供免费服务。", "x")["facts"][0]
        assert mode in row["modality"] and row["verification_status"] == "review"
    graph = build("东山馆设在宁镇。该馆提供借阅服务。", "x")
    assert graph["facts"][-1]["coreference_candidates"] == [
        graph["facts"][0]["fact_id"]
    ]
    assert not graph["edges"][0]["proven"]


def test_pronoun_reversal_and_omitted_owner():
    graph = build("晨星号，简称星号，于2020年在南港开幕。", "x")
    event = next(r for r in graph["facts"] if r["predicate"] == "time")
    assert event["subject"] == "晨星号" and event["object"] == "2020年"
    assert event["verification_status"] == "review"
    assert build("停工源于停电。", "x")["facts"][0]["verb"] == "源于"
    assert build("停电导致停工。", "x")["facts"][0]["verb"] == "导致"


def test_evidence_cannot_grant_or_alias_across_people():
    text = "王川担任主任。陈立担任副主任。"
    a, b = spans(text)[0]
    graph = build(
        text,
        "test",
        model_claims=[
            {"span": [a, b], "quote": text[a:b], "type": "identity"},
            {"span": [a, b], "quote": "陈立担任主任。", "type": "identity"},
        ],
    )
    assert (
        len(graph["suggestions"]) == 1 and not graph["suggestions"][0]["authorization"]
    )
    assert not graph["edges"] and all(not f["authorization"] for f in graph["facts"])
    assert graph["facts"][0]["subject"] == "王川"


def test_controlled_number_and_calendar():
    assert number("三百零九") == "309"
    assert number("一万二") == "一万二"
    assert number("二十二") == "22"
    assert number("二〇一二") == "2012"
    assert number("十二万") == "120000"
    assert number("一百二十三万四千五百六十七") == "1234567"


def test_no_unattributed_direct_claim_or_invalid_calendar():
    fact = build("据晨报，春会预计于2023年2月30日召开。", "obs")["facts"][0]
    assert fact["attribution"] == "晨报"
    assert "INVALID_DATE" in fact["issues"] and fact["verification_status"] == "review"


def test_conflicting_locations_and_untrusted_grants():
    text = "明珠馆位于东岸。明珠馆位于西岸。"
    graph = build(text, "x", authorized_spans=[(False, len(text.split("。")[0]) + 1)])
    assert all(
        f["verification_status"] == "conflict" and not f["authorization"]
        for f in graph["facts"]
    )


def test_table_scope_and_notes():
    text = "|名称|功率|\n|---|---|\n|青云机|20千瓦|\n注：限低速。"
    item = build(text, "x")["facts"][0]
    assert item["object"] == "20千瓦"
    assert [text[slice(*s)] for s in item["supports"]] == [
        "|名称|功率|",
        "|青云机|20千瓦|",
        "注：限低速。",
    ]
    assert item["verification_status"] == "review"
