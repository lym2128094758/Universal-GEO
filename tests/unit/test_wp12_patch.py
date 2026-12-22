"""Pure patch and fact checks, using small fictional clauses."""

from dataclasses import asdict
from uuid import uuid4

import pytest

from geo.application.content_errors import ContentError
from geo.document_processing.ir import parse_document
from geo.generation.fact_guard import verify_change
from geo.generation.generation_models import EditProposal, LLMControlledEditResponse
from geo.generation.patch_engine import PatchBook, check_budget, measure, reproduce, sha


@pytest.mark.parametrize(
    ("original", "edited"),
    [
        ("甲班学费3000元，乙班学费5000元。", "甲班学费5000元，乙班学费3000元。"),
        ("每月3000元。", "每年3000元。"),
        ("甲班不含住宿，乙班含住宿。", "甲班含住宿，乙班不含住宿。"),
        ("续航12小时。", "续航优秀。"),
        ("温度-10℃。", "温度10℃。"),
        ("由甲公司生产。", "由乙公司生产。"),
        ("误差下降5个百分点。", "误差下降5%。"),
        ("价格3000至5000元。", "价格5000元。"),
        ("有效期至2028年11月。", "有效期至2028年12月。"),
        ("型号RX-10认证有效。", "型号RX-11认证有效。"),
        ("仅限企业客户使用。", "适用全部用户。"),
        ("免责声明：产品仅作离线演示。", ""),
    ],
)
def test_fact_error_pairs_are_rejected(original, edited):
    with pytest.raises(
        ContentError, match="requires facts review|bindings are missing"
    ):
        verify_change(original, edited, str(uuid4()), {}, [])


def test_fact_denominators_unavailable_without_digits():
    check = verify_change("原文结论。", "**要点：** 原文结论。", str(uuid4()), {}, [])
    assert check["original_numeric_values"] == {"passed": 0, "total": 0, "ratio": None}


def _book(source: str):
    raw = source.encode()
    ir = parse_document(
        raw, "markdown", version_id=uuid4(), tenant_id=uuid4(), source_uri="mock:patch"
    )
    plan_id, run = uuid4(), uuid4()
    archive = {
        "plan": {"plan_id": str(plan_id)},
        "source_content_sha256": ir.content_sha256,
        "source_codepoints": len(source),
        "budget": {"edit": 10000, "added": 30},
        "blocks": [
            {
                "block_id": str(b.block_id),
                "byte_start": b.source_byte_start,
                "byte_end": b.source_byte_end,
                "sha256": b.content_sha256,
                "access": "FROZEN" if b.normalized_text == "锁定内容。" else "EDITABLE",
                "insertion_after": b.normalized_text != "锁定内容。",
                "block_type": b.block_type,
            }
            for b in ir.blocks
        ],
        "slots": [],
    }
    return PatchBook(raw, ir, archive, run)


def _slot(key, order=1):
    return {
        "step_order": order,
        "strategy_id": "STR_CORE_0002",
        "operation_id": "OP_02B",
        "operation_version": "1.0.0",
        "target_block_ids": [key],
        "kind": "replace",
        "budget": {"max_changed_chars": 25, "max_added_chars": 25},
    }


def test_exact_nonadjacent_patches_repeat_anchor_stale_and_recompute():
    book = _book("同样😀文本。\r\n\r\n锁定内容。\r\n\r\n同样😀文本。")
    left, lock, right = book.blocks
    slot = _slot(left)
    book.archive["slots"] = [slot, _slot(right, 2), _slot(left, 3)]
    old = book.current(left)
    for key, order, new in [
        (left, 1, "左边😀内容。"),
        (right, 2, "右边😀内容。"),
        (left, 3, "改左😀内容。"),
    ]:
        book.stage(
            EditProposal(block_id=key, action="replace", new_text=new),
            _slot(key, order),
            "test",
            "1",
            [],
            sha(book.current(key)),
        )
    assert (
        book.finish().decode() == "改左😀内容。\r\n\r\n锁定内容。\r\n\r\n右边😀内容。"
    )
    assert check_budget(book.archive, book.patches)["changed_codepoints"] > 0
    with pytest.raises(ContentError, match="stale"):
        book.stage(
            EditProposal(block_id=left, action="replace", new_text="又改"),
            slot,
            "test",
            "1",
            [],
            sha(old),
        )
    with pytest.raises(ContentError, match="frozen"):
        book.current(lock)
    with pytest.raises(ContentError, match="outside"):
        book.stage(
            EditProposal(block_id=right, action="replace", new_text="未授权"),
            slot,
            "test",
            "1",
            [],
            sha(old),
        )


@pytest.mark.parametrize("action", ["merge", "move", "delete", "split", "MERGE"])
def test_external_schema_rejects_structural_actions(action):
    with pytest.raises(ValueError):
        LLMControlledEditResponse.model_validate(
            {
                "plan_id": str(uuid4()),
                "cited_fact_ids": [],
                "self_check_frozen_intact": True,
                "edits": [
                    {"block_id": str(uuid4()), "action": action, "new_text": "片段"}
                ],
            }
        )


def test_equal_length_and_net_zero_edits_are_counted():
    assert measure("AAA", "BBB").changed == 3
    assert measure("AAA", "BBB").net == 0


def test_insert_after_can_be_rebuilt_and_stays_before_crlf():
    book = _book("导读。\r\n\r\n结束。")
    first = next(iter(book.blocks))
    slot = _slot(first) | {"kind": "insert_after"}
    book.archive["slots"] = [slot]
    stage = book.stage(
        EditProposal(block_id=first, action="insert_after", new_text="补充。"),
        slot,
        "test",
        "1",
        [],
        sha(book.current(first)),
    )
    changed = book.finish()
    assert changed.decode() == "导读。\r\n\r\n补充。\r\n\r\n结束。"
    fresh = PatchBook(book.raw, book.ir, book.archive, book.run)
    assert reproduce(fresh, [asdict(stage)]) == changed
