"""Database-scoped SEM-002 research previews over an immutable retained source."""

from collections.abc import Sequence
from dataclasses import dataclass
from uuid import UUID

from sqlalchemy.engine import Connection

from geo.application.edit_preflight import checked_source
from geo.document_processing.ir import PASTE_PARSER_VERSION
from geo.experiments.sentence_evidence import Evidence, Sufficiency, assess, extract
from geo.experiments.source_preview_sem002 import Preview, structure
from geo.generation.patch_engine import fail, parse_source
from geo.infrastructure.db.repos.plan_repo import scope
from geo.infrastructure.storage.local_store import LocalStore


@dataclass(frozen=True)
class EvidenceReview:
    result: Sufficiency
    observations: tuple[Evidence, ...]
    display: Preview | None
    source_sha256: str


def review_evidence(
    db: Connection,
    store: LocalStore,
    *,
    tenant: UUID,
    project: UUID,
    run: UUID,
    query: str,
    top_blocks: Sequence[int],
    allowlisted: frozenset[tuple[UUID, UUID]],
) -> EvidenceReview:
    """The trusted caller supplies the already authenticated isolation scope."""
    if type(store) is not LocalStore or (tenant, project) not in allowlisted:
        raise fail("ERR_PREVIEW_NOT_ELIGIBLE", "The source is outside local isolation.")
    report = scope(db, tenant=tenant, project=project, run=run, writing=False)
    if report["mode"] != "OFFLINE_SIMULATION" or report["action"] in {
        "HOLD_PUBLISH",
        "REJECT_UNRECOVERABLE",
        "AX_FIX_ONLY",
    }:
        raise fail(
            "ERR_PREVIEW_NOT_ELIGIBLE", "The source is held or outside isolation."
        )
    source, record, raw = checked_source(db, store, tenant, report)
    ir = parse_source(raw, record, {"parser_version": PASTE_PARSER_VERSION})
    if {str(b.block_id) for b in ir.blocks} != {b["block_id"] for b in source.blocks}:
        raise fail(
            "ERR_PREVIEW_SOURCE_PROFILE",
            "The retained source requires the original paste-parser snapshot.",
        )
    ids = {b.block_index: b.block_id for b in ir.blocks if b.block_type == "PARAGRAPH"}
    if not set(top_blocks) <= ids.keys():
        raise fail(
            "ERR_PREVIEW_SOURCE_PROFILE",
            "The retrieval candidates are outside the snapshot.",
        )
    evidence = extract(raw, ir)
    result = assess(query, evidence, tuple(ids[key] for key in top_blocks))
    frozen = frozenset(b["block_id"] for b in source.blocks if b["access"] == "FROZEN")
    budget = report["budget_snapshot"]
    cap = min(budget["added"], source.original_chars * budget["edit"] // 10000)
    preview = structure(raw, ir, result, evidence, frozen=frozen, max_inserted=cap)
    return EvidenceReview(result, evidence, preview, ir.content_sha256)
