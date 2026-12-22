"""Mechanical evidence proof for the closed-source templates."""

import pytest

from geo.generation.semantic_templates import LEGACY_POLICY, evidence_spans, variants


@pytest.mark.parametrize(
    ("strategy", "body"),
    [
        ("STR_CORE_0001", "申请资料由工作人员归档。结论：只接受已经签章的材料。"),
        (
            "STR_CORE_0002",
            "课程服务包括课前预习和课堂演练，所有课堂练习均由教务人员在现场说明。课程服务结束后由辅导老师登记练习完成情况，书面作业材料由学员在课堂内自行留存备查。",
        ),
        (
            "STR_CORE_0003",
            "问：如何办理现场交接？答：须出示授权证明后在指定办公室办理。",
        ),
        ("STR_CORE_0010", "服务主体：恒杉配送。该主体只接收已经完成登记的配送订单。"),
        ("STR_CORE_0014", "仅适用于携带有效登记凭证且完成岗前培训的指定工作人员。"),
    ],
)
def test_closed_source_evidence_reproduces_original_bytes(strategy, body):
    after = variants(strategy, body, LEGACY_POLICY)[0]
    spans = evidence_spans(strategy, body, after, LEGACY_POLICY)
    assert spans and after != body
    assert all(
        body.encode()[item["source_byte_start"] : item["source_byte_end"]]
        == after.encode()[item["candidate_byte_start"] : item["candidate_byte_end"]]
        for item in spans
    )
    assert not evidence_spans(strategy, body, after + "所有人员皆适用。")
    assert not variants(strategy, "<script>" + body)


def test_templates_hold_ambiguous_or_already_formatted_content():
    assert not variants(
        "STR_CORE_0010", "服务主体：甲公司与乙公司。甲和乙同列。该主体接受订单。"
    )
    assert not variants("STR_CORE_0014", "无条件适用于所有人。")
    assert not variants(
        "STR_CORE_0003", "问：如何提交一般材料？ 答：须提交指定材料，说明其用途。"
    )
