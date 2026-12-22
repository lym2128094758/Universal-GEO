"""Narrow source-only edits for GEO-SEM-002 research, with exact reversibility."""

import re
from collections.abc import Sequence
from dataclasses import dataclass
from difflib import unified_diff
from uuid import UUID

from geo.document_processing.ir import DocumentIR
from geo.document_processing.source_relations import analyze_relations, render_preview
from geo.experiments.sentence_evidence import Evidence, Sufficiency, _verified
from geo.generation.patch_engine import sha
from geo.generation.semantic_templates import POLICY, variants
from geo.verification.fact_gate import compare

QA = re.compile(r"^问[：:][^。！？\r\n]{3,150}[？?](?=\s*(?:答|回答)[：:])")


@dataclass(frozen=True)
class Insertion:
    offset: int
    data: bytes


@dataclass(frozen=True)
class Preview:
    source_sha256: str
    candidate_sha256: str
    candidate: bytes
    changes: tuple[Insertion, ...]
    diff: str
    wp13_component: str
    finding_codes: tuple[str, ...]
    operation: str
    candidate_registered: bool = False
    publication_eligible: bool = False


def structure(
    raw: bytes,
    ir: DocumentIR,
    judgment: Sufficiency,
    evidence: Sequence[Evidence],
    *,
    frozen: frozenset[str],
    max_inserted: int,
) -> Preview | None:
    _verified(raw, ir)
    if not judgment.structure_allowed:
        return None
    supporting = {key for sub in judgment.subquestions for key in sub.support_ids}
    block_ids = {
        str(e.block_id)
        for e in evidence
        if e.evidence_id in supporting and e.article_version_id == ir.article_version_id
    }
    relationships = analyze_relations(raw, ir)
    relationships["groups"] = [
        g for g in relationships["groups"] if g["block_id"] in block_ids
    ]
    view = render_preview(raw, ir, relationships, frozen)
    # Existing punctuation must already delimit a fact clause. Avoid introducing
    # a clause boundary at a colon where the qualifier may govern all list items.
    changes = tuple(
        Insertion(r["source_byte_offset"], r["inserted"].encode())
        for r in view["insertions"]
        if raw[: r["source_byte_offset"]].decode().rstrip().endswith(("；", ";"))
    )
    return preview(
        raw,
        ir,
        changes,
        frozen=frozen,
        max_inserted=max_inserted,
        operation="SEM002_SOURCE_GROUP_BREAK",
    )


def qa_layout(
    raw: bytes,
    ir: DocumentIR,
    block_id: UUID,
    *,
    frozen: frozenset[str],
    max_inserted: int,
) -> Preview | None:
    _verified(raw, ir)
    block = next((b for b in ir.blocks if b.block_id == block_id), None)
    if (
        block is None
        or block.block_type != "PARAGRAPH"
        or block.source_byte_start is None
    ):
        return None
    text = raw[block.source_byte_start : block.source_byte_end].decode()
    if match := QA.match(text):
        at = block.source_byte_start + len(text[: match.end()].encode())
        newline = b"\r\n" if b"\r\n" in raw else b"\n"
        return preview(
            raw,
            ir,
            (Insertion(at, newline * 2),),
            frozen=frozen,
            max_inserted=max_inserted,
            operation="SEM002_BOUND_QA_BREAK",
        )
    return None


def preview(
    raw: bytes,
    ir: DocumentIR,
    changes: Sequence[Insertion],
    *,
    frozen: frozenset[str],
    max_inserted: int,
    operation: str,
) -> Preview | None:
    _verified(raw, ir)
    if ir.input_format not in {"markdown", "text"} or ir.parser_version != "wp08-ir-3":
        raise ValueError(
            "Research display requires a retained Markdown or text version."
        )
    if max_inserted < 0 or sum(len(x.data.decode()) for x in changes) > max_inserted:
        return None
    if not changes:
        return None
    if not frozen <= {str(b.block_id) for b in ir.blocks}:
        raise ValueError("Unknown freeze anchors.")
    protected = [b for b in ir.blocks if str(b.block_id) in frozen]
    chunks = []
    cursor = 0
    for change in changes:
        if (
            not cursor < change.offset < len(raw)
            or change.data not in {b"\n\n", b"\r\n\r\n"}
            or any(
                b.source_byte_start is None
                or b.source_byte_start <= change.offset <= b.source_byte_end
                for b in protected
            )
        ):
            raise ValueError("Insertion overlaps source boundaries or frozen content.")
        piece = raw[cursor : change.offset]
        piece.decode()
        chunks.extend((piece, change.data))
        cursor = change.offset
    candidate = b"".join([*chunks, raw[cursor:]])
    original = raw.decode()
    revised = candidate.decode()
    findings = compare(original, revised, str(ir.article_version_id))
    wp13 = (
        "BLOCKED"
        if any(x.severity == "BLOCKED" for x in findings)
        else "REVIEW_REQUIRED"
        if findings
        else "PASSED"
    )
    result = Preview(
        sha(raw),
        sha(candidate),
        candidate,
        tuple(changes),
        "".join(
            unified_diff(
                original.splitlines(keepends=True),
                revised.splitlines(keepends=True),
                fromfile="original",
                tofile="research-preview",
            )
        ),
        wp13,
        tuple(x.code for x in findings),
        operation,
    )
    if restore(result) != raw:
        raise ValueError("Research edits must round-trip to the retained bytes.")
    return result


def restore(result: Preview) -> bytes:
    if sha(result.candidate) != result.candidate_sha256:
        raise ValueError("Research output hash changed.")
    raw = result.candidate
    total = sum(len(x.data) for x in result.changes)
    for change in reversed(result.changes):
        total -= len(change.data)
        at = change.offset + total
        if raw[at : at + len(change.data)] != change.data:
            raise ValueError("Research output differs from its insertion receipt.")
        raw = raw[:at] + raw[at + len(change.data) :]
    if sha(raw) != result.source_sha256:
        raise ValueError("Source hash differs after restoration.")
    return raw


def conclusion_and_duplicates(text: str) -> dict:
    """Expose existing closed conclusion behavior without assigning a new operation ID."""
    from geo.generation.quality import diagnose

    return {
        "conclusion_variant": variants("STR_CORE_0001", text, POLICY),
        "unchanged_quality": diagnose(text, text),
        "non_repeating_summary": "NEEDS_SEMANTIC_REVIEW",
    }

