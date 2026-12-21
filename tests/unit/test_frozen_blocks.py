from datetime import UTC, datetime
from uuid import UUID

import pytest

from geo.application.content_errors import ContentError
from geo.document_processing.frozen_blocks import Edit, freeze_blocks, verify_edits
from geo.document_processing.ir import parse_document


@pytest.mark.parametrize(
    "replacement",
    [
        "2026年价格3500元，不接受转让。",
        "2027年价格3000元，不接受转让。",
        "2026年价格3000美元，不接受转让。",
        "2026年价格3000元，接受转让。",
        "2026年所有人均可转让。",
        "",
    ],
)
def test_frozen_contract_and_allowed_unicode_prefix(replacement):
    original = "原始导读🐱\n2026年价格3000元，不接受转让。\n普通说明。".encode()
    ir = parse_document(
        original,
        "text",
        version_id=UUID(int=1),
        tenant_id=UUID(int=2),
        source_uri="fixture",
    )
    block = ir.blocks[1]
    mask = freeze_blocks(ir, {block.block_id: "合同事实"}, datetime.now(UTC))
    freeze = mask[0]
    with pytest.raises(ContentError, match="hard freeze"):
        verify_edits(
            original,
            ir,
            mask,
            (Edit(freeze.byte_start, freeze.byte_end, replacement.encode()),),
            original,
        )
    prefix = "允许插入🧪\n".encode()
    verify_edits(original, ir, mask, (Edit(0, 0, prefix),), prefix + original)
    with pytest.raises(ContentError):
        verify_edits(
            original,
            ir,
            mask,
            (),
            original[freeze.byte_end :] + original[: freeze.byte_end],
        )
    with pytest.raises(ContentError):
        verify_edits(original, ir, mask, (Edit(1, 1, b"x"),), original)


def test_html_entity_changes_rejected_and_table_parent_edges():
    original = b"<h1>Title</h1><p>A &amp; B</p><table><tr><th>Spec</th><td>10V</td></tr></table>"
    ir = parse_document(
        original,
        "html",
        version_id=UUID(int=1),
        tenant_id=UUID(int=2),
        source_uri="fixture",
    )
    block = next(b for b in ir.blocks if b.block_type == "PARAGRAPH")
    assert block.normalized_text == "A & B"
    mask = freeze_blocks(ir, {block.block_id: "引用"}, datetime.now(UTC))
    table, row, header, cell = (
        next(
            b
            for b in ir.blocks
            if b.block_type == kind
            and (not header_required or b.attributes["header"] == flag)
        )
        for kind, header_required, flag in (
            ("TABLE", False, False),
            ("TABLE_ROW", False, False),
            ("TABLE_CELL", True, True),
            ("TABLE_CELL", True, False),
        )
    )
    assert (
        row.parent_block_id == table.block_id
        and header.parent_block_id == cell.parent_block_id == row.block_id
    )
    start = original.index(b"&amp;")
    with pytest.raises(ContentError):
        verify_edits(original, ir, mask, (Edit(start, start + 5, b"&#38;"),), original)
