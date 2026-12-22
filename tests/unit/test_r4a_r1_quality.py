"""Exact checks for qualification changes and article quality diagnostics."""

import pytest

from geo.generation.quality import diagnose
from geo.generation.semantic_templates import LEGACY_POLICY, evidence_spans, variants
from geo.verification.fact_gate import compare


@pytest.mark.parametrize(
    "before,after",
    [
        (
            "仅适用于在校人员。下一批另行公告。",
            "仅适用于在校人员。\n\n下一批另行公告。",
        ),
        ("甲公司价格为300元。", "### 甲公司价格为300元。"),
        ("仅适用于持证且完成培训人员。", "仅适用于持证且完成培训人员。"),
    ],
)
def test_existing_fact_gate_accepts_supported_exact_formatting(before, after):
    assert not compare(before, after, "test")


@pytest.mark.parametrize(
    "before,after",
    [
        ("仅适用于持证且完成培训人员。", "适用于持证且完成培训人员。"),
        ("仅适用于持证且完成培训人员。", "仅适用于持证完成培训人员。"),
        ("仅适用于持证且完成培训人员。", "仅适用于持证或完成培训人员。"),
        ("甲公司价格为300元。", "乙公司价格为300元。"),
        (
            "甲公司价格为300元。乙公司价格为400元。",
            "甲公司价格为400元。乙公司价格为300元。",
        ),
        ("优惠有效期为2026年1月至3月。", "优惠有效期为2026年1月至9月。"),
        ("仅适用于持证的本地员工。", "适用于所有人。"),
        ("在校学生样本的满意度为92%。", "满意度为92%。"),
        ("由甲公司公布，甲公司价格为300元。", "由乙公司公布，甲公司价格为300元。"),
        ("仅适用于持证且完成培训人员。", "提醒：适用于持证或完成培训人员。"),
    ],
)
def test_strict_fact_errors_remain_blocked(before, after):
    assert "BLOCKED" in {item.severity for item in compare(before, after, "test")}


def test_boundary_label_proof_requires_exact_source_and_label():
    sid = "STR_CORE_0014"
    source = "仅适用于携带有效登记凭证且完成岗前安全培训的检修对象。"
    (expected,) = variants(sid, source)
    assert evidence_spans(sid, source, expected)
    assert not evidence_spans(sid, source, expected.replace("且", "或"))
    assert not evidence_spans(sid, source, expected.replace("原文适用边界", "独立证实"))
    # The fact gate alone cannot assume presentation intent from candidate text.
    assert compare(source, expected, "test")


def test_repeat_diagnostics_distinguish_existing_duplicate_from_new():
    before = "甲公司只接收本地订单。甲公司只接收本地订单。乙公司只接收本地订单。"
    after = "原文摘录：甲公司只接收本地订单。 " + before
    data = diagnose(before, after)
    assert data["original_repeated"] == {"甲公司只接收本地订单。": 2}
    assert data["new_repeated"] == {"甲公司只接收本地订单。": 1}
    assert data["added_sentences"] == 1 and data["removed_sentences"] == 0
    assert data["sentence_evidence"][0]["source_sentence_indexes"] == [0, 1]
    assert not diagnose(before, before)["new_repeated"]


def test_conclusion_moved_once_and_summary_fails_closed():
    body = "申请资料由工作人员归档。结论：只接受已经签章的材料。"
    sid = "STR_CORE_0001"
    (historical,) = variants(sid, body, LEGACY_POLICY)
    (proposed,) = variants(sid, body)
    assert diagnose(body, historical)["new_repeated"]
    assert proposed == "结论：只接受已经签章的材料。申请资料由工作人员归档。"
    assert all(
        body.encode()[span["source_byte_start"] : span["source_byte_end"]]
        == proposed.encode()[span["candidate_byte_start"] : span["candidate_byte_end"]]
        for span in evidence_spans(sid, body, proposed)
    )
    assert not variants(sid, "结论：只接受签章材料。前台办理。结论：只接受签章材料。")
    assert not variants(sid, "前台办理。结论：依据上述条件审批。")
    assert not variants("STR_CORE_0002", body * 10)
