"""Independent synthetic regression for binding, equivalence and structure."""

from dataclasses import asdict, replace

import pytest
from test_wp12_patch import _book, _slot

from geo.document_processing.ir import parse_document
from geo.generation.generation_models import EditProposal
from geo.generation.patch_engine import sha
from geo.verification.cascade_scan import scan
from geo.verification.document_integrity import verify_document
from geo.verification.fact_gate import compare
from geo.verification.verification_policy import disposition


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("甲班学费3000元，乙班学费5000元。", "甲班学费5000元，乙班学费3000元。"),
        ("每月3000元。", "每年3000元。"),
        ("甲班不含住宿，乙班含住宿。", "甲班含住宿，乙班不含住宿。"),
        ("续航12小时。", "续航优秀。"),
        ("温度-10℃。", "温度10℃。"),
        ("由甲公司生产。", "由乙公司生产。"),
        ("甲班限应届生，乙班限往届生。", "甲班限往届生，乙班限应届生。"),
        ("仅限北京校区。", "仅限上海校区。"),
        ("原料产地为四川。", "原料产地为云南。"),
        ("每月缴纳360元，教材另计。", "每月缴纳360元，含教材。"),
        ("在校学生可申请。", "所有人可申请。"),
        ("优惠仅在周日生效。", "优惠仅在周六生效。"),
    ],
)
def test_twelve_binding_traps(before, after):
    assert (
        disposition(list(compare(before, after, "fixture")), "OFFLINE_RESEARCH")
        == "BLOCKED"
    )


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("一年保修。", "保修期为一年。"),
        ("费用为3,200元。", "费用为3200元。"),
        ("价格为100元。", "售价为100元。"),
        ("重量1000克。", "重量1千克。"),
        ("功率1000W。", "功率1kW。"),
        ("温度-10℃。", "温度零下10摄氏度。"),
        ("活动在2026年6月9日。", "活动在2026-06-09。"),
        ("重量三克。", "重量3克。"),
        ("甲班学费3000元，乙班学费5000元。", "乙班学费5000元，甲班学费3000元。"),
    ],
)
def test_narrow_equivalence(before, after):
    assert compare(before, after, "fixture") == ()


def test_unknown_and_paid_period():
    assert (
        disposition(
            list(compare("晴天抵达。", "阴天结束。", "fixture")), "OFFLINE_RESEARCH"
        )
        == "REVIEW_REQUIRED"
    )
    assert compare("每月3000元。", "每年36000元。", "fixture")
    assert disposition([], "PRODUCTION") == "VERIFIER_UNAVAILABLE"


def test_structure_extra_move_duplicate_and_valid_shift():
    book = _book("A说明。\n\n锁定内容。")
    key, _ = book.blocks
    slot = _slot(key) | {"allowed_fact_ids": []}
    book.archive["slots"] = [slot]
    patch = book.stage(
        EditProposal(block_id=key, action="replace", new_text="A完整说明。"),
        slot,
        "fixture",
        "1",
        [],
        sha(book.current(key)),
    )
    patches = [asdict(patch)]
    output = book.finish()

    def check(raw, candidate_ir=None):
        return verify_document(
            book.raw,
            raw,
            book.ir,
            book.archive,
            patches,
            book.run,
            candidate_ir=candidate_ir,
        )

    normal = check(output)
    assert normal.frozen_intact and normal.codes == ()
    assert check(output + "\n\n保证百分百退款。".encode()).codes == (
        "WP13_UNAUTHORIZED_BYTES",
    )
    assert check("锁定内容。\n\nA完整说明。".encode()).codes == (
        "WP13_UNAUTHORIZED_BYTES",
    )
    duplicate = replace(
        normal.candidate_ir,
        blocks=normal.candidate_ir.blocks + normal.candidate_ir.blocks[:1],
    )
    assert check(output, duplicate).codes == ("WP13_CANDIDATE_DUPLICATE_BLOCK_ID",)


def test_explicit_cascade_tables_and_faq():
    book = _book(
        "# 课程\n\n甲班学费3000元。\n\n| 主体 | 学费 |\n| --- | --- |\n| 甲班 | 5000元 |\n\n## 常见问题\n\n甲班学费3000元。"
    )
    assert len(scan(book.ir)) == 1
    assert scan(book.ir)[0]["subject"] == "甲班"
    assert (
        scan(
            parse_document(
                book.raw.replace(b"5000", b"3000"),
                "markdown",
                version_id=book.ir.article_version_id,
                tenant_id=book.ir.tenant_id,
                source_uri="mock",
            )
        )
        == []
    )


def test_large_exact_decimal_cannot_hide_a_fact_change():
    assert compare(
        "价格为123456789012345678901234567890元。",
        "价格为123456789012345678901234567891元。",
        "fixture",
    )
