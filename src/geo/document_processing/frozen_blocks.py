"""Check byte edits against a version-bound freeze mask."""

from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from itertools import pairwise
from uuid import UUID, uuid5

from geo.application.content_errors import ContentError, invalid
from geo.document_processing.ir import DocumentIR


@dataclass(frozen=True)
class Freeze:
    freeze_id: UUID
    article_version_id: UUID
    block_id: UUID
    byte_start: int
    byte_end: int
    original_sha256: str
    freeze_reason: str
    freeze_source: str
    created_at: datetime


@dataclass(frozen=True)
class Edit:
    start: int
    end: int
    replacement: bytes


def freeze_blocks(
    ir: DocumentIR, targets: dict[UUID, str], stamp: datetime, *, source: str = "user"
) -> tuple[Freeze, ...]:
    result = []
    for identifier, reason in targets.items():
        block = next(
            (value for value in ir.blocks if value.block_id == identifier), None
        )
        if (
            block is None
            or block.source_byte_start is None
            or block.source_byte_end is None
            or block.content_sha256 is None
            or not reason.strip()
        ):
            raise invalid("Freeze requires an exactly positioned block and a reason.")
        result.append(
            Freeze(
                uuid5(identifier, "wp08-freeze"),
                ir.article_version_id,
                identifier,
                block.source_byte_start,
                block.source_byte_end,
                block.content_sha256,
                reason,
                source,
                stamp,
            )
        )
    record = tuple(sorted(result, key=lambda row: row.byte_start))
    if any(left.byte_end > right.byte_start for left, right in pairwise(record)):
        raise invalid("Freeze ranges overlap.")
    return record


def verify_edits(
    raw: bytes,
    ir: DocumentIR,
    mask: tuple[Freeze, ...],
    edits: tuple[Edit, ...],
    output: bytes,
) -> None:
    """Accept only a reconstructed ordered patch. Matching text elsewhere proves nothing."""
    text = raw.decode()
    boundaries = {0}
    cursor = 0
    for char in text:
        cursor += len(char.encode())
        boundaries.add(cursor)
    if sha256(raw).hexdigest() != ir.content_sha256:
        raise ContentError(409, "ERR_GATE_BLOCKED", "Source hash changed.")
    for freeze in mask:
        if (
            freeze.article_version_id != ir.article_version_id
            or sha256(raw[freeze.byte_start : freeze.byte_end]).hexdigest()
            != freeze.original_sha256
        ):
            raise ContentError(
                409, "ERR_GATE_BLOCKED", "Freeze mask no longer matches the source."
            )
    if edits and ir.input_format == "html":
        raise ContentError(409, "ERR_GATE_BLOCKED", "HTML source is read-only.")
    unresolved = set()
    by_id = {block.block_id: block for block in ir.blocks}
    for block in ir.blocks:
        if block.position_status == "EXACT":
            continue
        scope = by_id.get(block.parent_block_id)
        while scope and scope.position_status != "EXACT":
            scope = by_id.get(scope.parent_block_id)
        unresolved.add(
            (scope.source_byte_start, scope.source_byte_end) if scope else (0, len(raw))
        )

    def touches(change: Edit, left: int, right: int) -> bool:
        if change.start == change.end:
            return left <= change.start <= right
        return change.start < right and change.end > left

    previous = 0
    parts: list[bytes] = []
    for edit in edits:
        if (
            edit.start not in boundaries
            or edit.end not in boundaries
            or not previous <= edit.start <= edit.end
        ):
            raise invalid("Edits must be ordered UTF-8 byte ranges.")
        if any(touches(edit, f.byte_start, f.byte_end) for f in mask):
            raise ContentError(
                409, "ERR_GATE_BLOCKED", "Edit intersects a hard freeze."
            )
        if any(touches(edit, left, right) for left, right in unresolved):
            raise ContentError(
                409, "ERR_GATE_BLOCKED", "The source has unresolved block positions."
            )
        try:
            edit.replacement.decode("utf-8")
        except UnicodeError:
            raise invalid("Replacement must be UTF-8.") from None
        parts.extend((raw[previous : edit.start], edit.replacement))
        previous = edit.end
    parts.append(raw[previous:])
    if b"".join(parts) != output:
        raise ContentError(
            409, "ERR_GATE_BLOCKED", "Output is not the validated patch."
        )
