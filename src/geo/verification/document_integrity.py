"""WP13 reconstructs the candidate and proves it fits the approved document topology."""

from dataclasses import dataclass
from hashlib import sha256
from uuid import UUID

from geo.application.content_errors import ContentError
from geo.document_processing.audience_layout import (
    OPERATION,
    POLICY,
    structure_audience,
)
from geo.document_processing.ir import DocumentIR, parse_document
from geo.generation import exec001_source, open_slots
from geo.generation.patch_engine import PatchBook, reproduce
from geo.generation.semantic_templates import BY_OPERATION, evidence_spans
from geo.generation.semantic_templates import PROFILES as SEMANTIC_PROFILES


@dataclass(frozen=True)
class Integrity:
    candidate_ir: DocumentIR | None
    codes: tuple[str, ...]
    frozen_intact: bool


def _shape(ir: DocumentIR, ignored: set[UUID]) -> tuple:
    indexes = {
        block.block_id: index
        for index, block in enumerate(
            item for item in ir.blocks if item.block_id not in ignored
        )
    }
    return tuple(
        (
            block.block_type,
            block.heading_level,
            indexes.get(block.parent_block_id, -1 if block.parent_block_id else None),
        )
        for block in ir.blocks
        if block.block_id not in ignored
    )


def _duplicates(ir: DocumentIR) -> bool:
    return len({b.block_id for b in ir.blocks}) != len(ir.blocks)


def verify_document(
    raw: bytes,
    candidate: bytes,
    source_ir: DocumentIR,
    archive: dict,
    patches: list[dict],
    run: UUID,
    *,
    candidate_ir: DocumentIR | None = None,
) -> Integrity:
    if _duplicates(source_ir):
        return Integrity(None, ("WP13_SOURCE_DUPLICATE_BLOCK_ID",), False)
    try:
        parsed = parse_document(
            candidate,
            source_ir.input_format,
            version_id=source_ir.article_version_id,
            tenant_id=source_ir.tenant_id,
            source_uri=source_ir.source_uri,
            parser_version=source_ir.parser_version,
        )
    except (ValueError, RecursionError):
        return Integrity(None, ("WP13_CANDIDATE_INVALID",), False)
    if _duplicates(parsed) or (candidate_ir is not None and _duplicates(candidate_ir)):
        return Integrity(None, ("WP13_CANDIDATE_DUPLICATE_BLOCK_ID",), False)
    if candidate_ir is not None and candidate_ir != parsed:
        return Integrity(None, ("WP13_CANDIDATE_BLOCK_GRAPH_MISMATCH",), False)
    by_step = {s["step_order"]: s for s in archive["slots"]}
    isolated_layout = None
    exec_summary = None
    seen = set()
    last = 0
    for patch in patches:
        order, target = patch.get("step_order"), patch.get("block_id")
        slot = by_step.get(order)
        identity = order, target
        if (
            slot is None
            or identity in seen
            or order < last
            or target not in slot["target_block_ids"]
            or patch.get("action") not in {"replace", "insert_after"}
        ):
            return Integrity(parsed, ("WP13_UNAUTHORIZED_PATCH",), False)
        action = patch["action"]
        after = patch["after"]
        if archive.get("operation_profile") == open_slots.PROFILE:
            recipe = open_slots.RECIPES.get(slot["strategy_id"])
            value = after.lstrip("\r\n") if action == "insert_after" else after
            before = patch["before"]
            if (
                recipe is None
                or patch.get("operation_id") != recipe.operation
                or slot["operation_id"] != recipe.operation
                or patch.get("executor_id") != open_slots.PROFILE
                or patch.get("operation_version") != open_slots.VERSION
                or patch.get("executor_version") != open_slots.VERSION
                or action != recipe.action
                or set(patch["cited_fact_ids"]) != set(slot["allowed_fact_ids"])
                or not open_slots.structural_ok(recipe, before, value)
            ):
                return Integrity(parsed, ("WP13_OPEN_SLOT_CONTRACT",), False)
        semantic = BY_OPERATION.get(slot["operation_id"])
        if semantic is not None and (
            archive.get("operation_profile") not in SEMANTIC_PROFILES
            or patch.get("operation_id") != slot["operation_id"]
            or patch.get("operation_version")
            != SEMANTIC_PROFILES[archive["operation_profile"]]
            or slot["strategy_id"] != semantic
            or action != "replace"
            or patch["cited_fact_ids"]
            or not evidence_spans(
                semantic, patch["before"], after, archive["operation_profile"]
            )
        ):
            return Integrity(parsed, ("WP13_SEMANTIC_PROOF_INVALID",), False)
        if patch.get("operation_id") == OPERATION:
            layout = structure_audience(patch["before"])
            if (
                archive.get("operation_profile") != POLICY
                or slot["operation_id"] != OPERATION
                or len(patches) != 1
                or action != "replace"
                or patch["cited_fact_ids"]
                or layout is None
                or layout["display"] != after
            ):
                return Integrity(parsed, ("WP13_UNAUTHORIZED_STRUCTURE",), False)
            isolated_layout = patch
        elif (
            archive.get("operation_profile") == exec001_source.PROFILE
            and slot["operation_id"] == exec001_source.OPS[exec001_source.SUMMARY]
        ):
            if (
                exec_summary is not None
                or action != "replace"
                or patch["cited_fact_ids"]
                or not after.startswith(exec001_source.LABEL)
                or not after.endswith(patch["before"])
            ):
                return Integrity(parsed, ("WP13_EXEC001_STRUCTURE_INVALID",), False)
            exec_summary = patch
        elif action == "replace" and (
            "\n" in after.rstrip("\r\n") or "\r" in after.rstrip("\r\n")
        ):
            return Integrity(parsed, ("WP13_UNAUTHORIZED_STRUCTURE",), False)
        if action == "insert_after":
            line = after.lstrip("\r\n")
            if (
                not line
                or "\n" in line
                or "\r" in line
                or line.lstrip().startswith(("#", "|", ">", chr(96), "<"))
            ):
                return Integrity(parsed, ("WP13_UNAUTHORIZED_STRUCTURE",), False)
        if (
            patch.get("plan_id") != archive["plan"]["plan_id"]
            or patch.get("source_version_id") != str(source_ir.article_version_id)
            or not set(patch.get("cited_fact_ids", ())) <= set(slot["allowed_fact_ids"])
        ):
            return Integrity(parsed, ("WP13_PATCH_SCOPE_MISMATCH",), False)
        seen.add(identity)
        last = order
    try:
        book = PatchBook(raw, source_ir, archive, run)
        expected = reproduce(book, patches)
    except (ContentError, ValueError, TypeError, KeyError, AttributeError):
        return Integrity(parsed, ("WP13_PATCH_REPLAY_REJECTED",), False)
    if expected != candidate or sha256(candidate).hexdigest() != parsed.content_sha256:
        return Integrity(parsed, ("WP13_UNAUTHORIZED_BYTES",), False)

    # Locate genuine insertion blocks using authoritative byte positions, not
    # shared text. Include the net byte delta of earlier and same-target edits.
    state_delta = {
        key: len(data)
        - len(raw[book.blocks[key]["byte_start"] : book.blocks[key]["byte_end"]])
        for key, data in book.states.items()
    }
    ignored = set()
    if exec_summary:
        left = exec_summary["original_byte_start"]
        shift = sum(
            delta
            for key, delta in state_delta.items()
            if book.blocks[key]["byte_end"] <= left
        )
        prefix = (
            exec_summary["after"][: -len(exec_summary["before"])]
            .rstrip("\r\n")
            .encode()
        )
        start = left + shift
        inserted = [
            b
            for b in parsed.blocks
            if b.source_byte_start == start
            and b.source_byte_end == start + len(prefix)
            and b.block_type == "PARAGRAPH"
        ]
        if len(inserted) != 1:
            return Integrity(parsed, ("WP13_EXEC001_STRUCTURE_INVALID",), True)
        ignored.add(inserted[0].block_id)
    for key, data in sorted(
        book.appended.items(), key=lambda item: book.blocks[item[0]]["byte_end"]
    ):
        end = book.blocks[key]["byte_end"]
        shift = sum(
            delta
            for other, delta in state_delta.items()
            if book.blocks[other]["byte_end"] <= end
        )
        shift += sum(
            len(value)
            for other, value in book.appended.items()
            if book.blocks[other]["byte_end"] < end
        )
        inserted = data.lstrip(b"\r\n")
        start = end + shift + len(data) - len(inserted)
        located = [
            b
            for b in parsed.blocks
            if b.source_byte_start == start
            and b.source_byte_end == start + len(inserted)
            and b.block_type == "PARAGRAPH"
        ]
        if len(located) != 1:
            return Integrity(parsed, ("WP13_INSERTED_BLOCK_UNRESOLVED",), True)
        ignored.add(located[0].block_id)
    if isolated_layout:
        start = isolated_layout["original_byte_start"]
        end = start + len(isolated_layout["after"].encode())
        split = [
            block
            for block in parsed.blocks
            if block.source_byte_start is not None
            and start <= block.source_byte_start < end
        ]
        layout = structure_audience(isolated_layout["before"])
        if (
            len(split) != 1 + len(layout["offsets"])
            or split[0].source_byte_start != start
            or split[-1].source_byte_end != end
            or any(
                b.block_type != "PARAGRAPH"
                or b.parent_block_id != split[0].parent_block_id
                for b in split
            )
        ):
            return Integrity(parsed, ("WP13_STRUCTURE_CHANGED",), True)
        ignored.update(b.block_id for b in split[1:])
    if _shape(source_ir, set()) != _shape(parsed, ignored):
        return Integrity(parsed, ("WP13_STRUCTURE_CHANGED",), True)
    return Integrity(parsed, (), True)
