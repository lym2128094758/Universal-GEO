"""Regression for positioned Markdown cells and bounded unknown nodes."""

from datetime import UTC, datetime
from hashlib import sha256
from uuid import uuid4

import pytest

from geo.application.content_errors import ContentError
from geo.document_processing.frozen_blocks import Edit, freeze_blocks, verify_edits
from geo.document_processing.ir import parse_document


@pytest.mark.parametrize("newline", ["\r\n", "\n"])
def test_cells_and_unrelated_prose_edit(newline):
    body = newline.join(
        [
            "重复😀",
            "",
            "| 项目 | Value | Empty |",
            "| :--- | :---: | ---: |",
            r"| 重复😀 | a\|b | |",
            "| 重复😀 | " + chr(96) + "a|b" + chr(96) + " | |",
            "",
            "| Key | Key |",
            "| --- | --- |",
            "| same | same |",
            "",
        ]
    )
    raw = body.encode()
    ir = parse_document(
        raw, "markdown", version_id=uuid4(), tenant_id=uuid4(), source_uri="fixture"
    )
    cells = [b for b in ir.blocks if b.block_type == "TABLE_CELL"]
    assert len(cells) == 13
    assert all(b.position_status == "EXACT" for b in cells)
    assert len({b.block_id for b in cells}) == len(cells)
    for block in cells:
        piece = raw[block.source_byte_start : block.source_byte_end]
        assert piece.decode() == body[block.source_start : block.source_end]
        assert sha256(piece).hexdigest() == block.content_sha256
    assert [b.normalized_text for b in cells[3:9]] == [
        "重复😀",
        "a|b",
        "",
        "重复😀",
        chr(96) + "a|b" + chr(96),
        "",
    ]
    tables = [b for b in ir.blocks if b.block_type == "TABLE"]
    assert len(tables) == 2
    mask = freeze_blocks(
        ir, {b.block_id: "fixture table freeze" for b in tables}, datetime.now(UTC)
    )
    stop = len("重复😀".encode())
    edit = Edit(0, stop, "原文导读".encode())
    verify_edits(raw, ir, mask, (edit,), edit.replacement + raw[stop:])
    with pytest.raises(ContentError, match="freeze"):
        verify_edits(
            raw,
            ir,
            mask,
            (Edit(tables[0].source_byte_start, tables[0].source_byte_start, b"x"),),
            raw,
        )


def test_malformed_row_remains_unknown_but_other_paragraph_is_editable():
    raw = (
        "Intro\n\n| A | B |\n| --- | --- |\n| "
        + chr(96)
        + "open | value | rogue |\n\nOutro"
    ).encode()
    ir = parse_document(
        raw, "markdown", version_id=uuid4(), tenant_id=uuid4(), source_uri="fixture"
    )
    assert any(b.position_status == "UNKNOWN" for b in ir.blocks)
    verify_edits(raw, ir, (), (Edit(0, 5, b"Name"),), b"Name" + raw[5:])
    start = raw.index(b"rogue")
    with pytest.raises(ContentError, match="unresolved"):
        verify_edits(raw, ir, (), (Edit(start, start + 5, b"safe"),), raw)


def test_legacy_parser_reproduces_unknown_table_cells():
    raw = b"Title\n\n| AA | BB |\n| --- | --- |\n| XX | YY |"
    version, tenant = uuid4(), uuid4()
    legacy = parse_document(
        raw,
        "markdown",
        version_id=version,
        tenant_id=tenant,
        source_uri="fixture",
        parser_version="wp08-ir-1",
    )
    fresh = parse_document(
        raw, "markdown", version_id=version, tenant_id=tenant, source_uri="fixture"
    )
    assert any(
        b.source_start is None for b in legacy.blocks if b.block_type == "TABLE_CELL"
    )
    assert fresh.parser_version != legacy.parser_version
    assert all(b.source_start is not None for b in fresh.blocks)
