"""Read-only evidence units with exact source coordinates for context gates."""

import re
from dataclasses import dataclass

from geo.document_processing.ir import DocumentIR

_READER = frozenset({"PARAGRAPH", "LIST_ITEM", "TABLE_ROW", "TABLE_CELL", "QUOTE"})
_MARKUP = re.compile(r"^\s*(?:(?:>\s*)+|(?:[-+*]|\d+[.)])\s+)+")


@dataclass(frozen=True)
class ContextUnit:
    id: str
    text: str
    heading_path: tuple[str, ...]
    block_index: int
    byte_start: int
    byte_end: int
    kind: str


def context_units(ir: DocumentIR) -> tuple[ContextUnit, ...]:
    """Collect kept content, including evidence that an executor may never edit."""
    result = []
    row_ranges = [
        (b.source_byte_start, b.source_byte_end)
        for b in ir.blocks
        if b.block_type == "TABLE_ROW" and b.source_byte_start is not None
    ]
    for block in ir.blocks:
        raw = block.original_text
        start, end = block.source_byte_start, block.source_byte_end
        if (
            block.block_type not in _READER
            or not raw
            or start is None
            or end is None
            or (
                block.block_type == "TABLE_CELL"
                and any(lo <= start and end <= hi for lo, hi in row_ranges)
            )
        ):
            continue
        if block.block_type == "TABLE_ROW":
            body = " ".join(
                cell.strip()
                for cell in raw.strip().strip("|").split("|")
                if cell.strip()
            )
        elif block.block_type == "PARAGRAPH":
            # The Markdown IR also retains unsupported nested lists/quotes as prose.
            body = "\n".join(_MARKUP.sub("", line).strip() for line in raw.splitlines())
        else:
            body = _MARKUP.sub("", raw).strip()
        if body.strip():
            result.append(
                ContextUnit(
                    str(block.block_id),
                    body,
                    block.heading_path,
                    block.block_index,
                    start,
                    end,
                    block.block_type,
                )
            )
    return tuple(result)
