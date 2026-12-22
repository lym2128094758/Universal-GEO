"""Read-only, scoped proposal checks before a plan is written."""

from typing import Literal
from uuid import UUID

from geo.application.plan_review import current_source
from geo.decision.scheme_zero import _fact_context
from geo.generation.executor_registry import IMPLEMENTED
from geo.generation.patch_engine import fail, sha
from geo.infrastructure.db.repos.retention_repo import raw_record, read_verified

PreviewMode = Literal[
    "SOURCE_PRESERVING", "KNOWLEDGE_ENHANCED", "PROFESSIONAL_OPTIMIZATION"
]


def assess(source, *, mode: PreviewMode, operation_id: str, block_id: UUID | None):
    operation = source.operations.get(operation_id)
    candidate = next(
        (
            c
            for c in source.report["candidate_strategy_pool"]
            if any(op["operation_id"] == operation_id for op in c["operations"])
        ),
        {},
    )
    block = next((b for b in source.blocks if b["block_id"] == str(block_id)), None)
    reasons = []
    if mode == "PROFESSIONAL_OPTIMIZATION":
        reasons.append("DESIGN_ONLY")
    if source.report["mode"] != "OFFLINE_SIMULATION":
        reasons.append("OFFLINE_ONLY")
    if source.report["action"] in {
        "HOLD_PUBLISH",
        "REJECT_UNRECOVERABLE",
        "AX_FIX_ONLY",
        "NO_OP",
    }:
        reasons.append("TASK_GATE")
    if not operation or not candidate.get("planning_eligible"):
        reasons.append("OPERATION_NOT_SELECTED")
    if block is None or block["byte_start"] is None:
        reasons.append("TARGET_NOT_LOCATED")
    elif block["access"] != "EDITABLE":
        reasons.append("TARGET_PROTECTED")
    if candidate.get("missing_fact_types") or (
        mode == "KNOWLEDGE_ENHANCED" and not source.fact_refs
    ):
        reasons.append("APPROVED_EVIDENCE_NEEDED")
    spec = IMPLEMENTED.get(operation_id)
    if mode == "SOURCE_PRESERVING" or not spec or not spec.supports_offline:
        reasons.append("PREVIEW_EXECUTOR_UNAVAILABLE")
    return {
        "mode": mode,
        "operation_id": operation_id,
        "candidate_recalled": bool(candidate.get("candidate_eligible")),
        "strategy_eligible": bool(candidate.get("planning_eligible")),
        "target_located": block is not None and block["byte_start"] is not None,
        "operation_executable": False,
        "executed": False,
        "verification": "NOT_RUN",
        "publication_eligible": False,
        "reasons": reasons or ["EXISTING_APPROVED_GENERATION_PATH_REQUIRED"],
    }


def checked_source(db, store, tenant, report):
    source, now = current_source(db, store, tenant, report, review=True)
    record = raw_record(db, UUID(report["article_version_id"]))
    if record is None:
        raise fail("ERR_GENERATION_SOURCE_STALE", "Original unavailable.")
    raw = read_verified(store, record)
    if sha(raw) != source.content_sha256:
        raise fail("ERR_GENERATION_SOURCE_STALE", "Original changed after binding.")
    _, disputed, expired = _fact_context(
        db, UUID(report["project_id"]), now, raw.decode()
    )
    if disputed or expired:
        raise fail("ERR_PREVIEW_FACT_HOLD", "Current source facts require review.")
    return source, record, raw
