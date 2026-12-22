"""Plan revisions and scoped reviewer attestation."""

from copy import deepcopy
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.engine import Connection

from geo.application.content_errors import forbidden
from geo.decision.plan_builder import (
    PlanSource,
    bind_source,
    blocked,
    build,
    finish_archive,
    validate_archive,
)
from geo.decision.plan_models import Override, ReviewRequest, digest
from geo.infrastructure.db.repos import plan_repo
from geo.infrastructure.storage.object_store import ObjectStore


def current_source(
    db: Connection,
    store: ObjectStore,
    tenant: UUID,
    report: dict,
    *,
    review: bool = False,
) -> tuple[PlanSource, datetime]:
    now = db.scalar(text("SELECT clock_timestamp()"))
    return bind_source(db, store, tenant, report, now, for_review=review), now


def load_archive(row: dict, source: PlanSource) -> dict:
    archive = row["archive"]
    if (
        digest(archive) != row["plan_sha256"]
        or archive["decision_id"] != source.report["decision_id"]
        or archive["scope"]["project_id"] != source.report["project_id"]
        or archive["scope"]["tenant_id"] != source.report["tenant_id"]
        or archive["plan_revision"] != row["revision"]
    ):
        raise blocked(
            "ERR_PLAN_ARCHIVE_INVALID", "Plan archive integrity check failed."
        )
    validate_archive(archive, source)
    return archive


def plan_view(db: Connection, row: dict, source: PlanSource, *, current: bool) -> dict:
    archive = load_archive(row, source)
    review = next(
        (
            r
            for r in plan_repo.reviews(db, UUID(archive["decision_id"]))
            if r["plan_id"] == row["plan_id"]
        ),
        None,
    )
    return {
        **archive,
        "plan_hash": row["plan_sha256"],
        "current_revision": current,
        "review_status": review["action"] if review else "PENDING",
        "plan_valid": True,
        "review_approved": bool(review and review["action"] == "APPROVE" and current),
        "execution_eligible": False,
        "publication_eligible": False,
        "deliverable_for_execution": False,
        "execution_blockers": sorted(
            {"WP12_EXECUTION_DISABLED"}
            | ({"SUPERSEDED_PLAN"} if not current else set())
            | (
                {"DECISION_EXECUTION_BLOCKED"}
                if not source.report["execution_eligible"]
                else set()
            )
            | ({"INCOMPLETE_OPERATION_BINDING"} if archive["unbound"] else set())
            | {
                reason
                for slot in archive["slots"]
                for reason in slot["blocked_reasons"]
            }
        ),
    }


def create(db: Connection, source: PlanSource, now: datetime) -> tuple[int, UUID]:
    report = source.report
    run = UUID(report["decision_id"])
    previous = plan_repo.latest(db, run)
    if previous:
        load_archive(previous, source)
        return 200, previous["plan_id"]
    plan_id = uuid4()
    archive = build(source, plan_id, now)
    plan_hash = digest(archive)
    plan_repo.insert_plan(db, archive, plan_hash)
    plan_repo.audit(
        db,
        report,
        report["tenant_id"],
        "WP11_PLAN_BUILT",
        plan_id,
        {"plan_hash": plan_hash, "decision_id": report["decision_id"]},
    )
    return 201, plan_id


def restrict(
    archive: dict, changes: Override, source: PlanSource, child_id: UUID, at: datetime
) -> tuple[dict, list[str]]:
    child = deepcopy(archive)
    applied = []
    for name, requested in {
        "edit": changes.edit_basis_points,
        "added": changes.added_chars,
        "cost": changes.cost_cny_1e4,
    }.items():
        if requested is None:
            continue
        prev = child["budget"][name]
        if requested > prev:
            raise blocked(
                "ERR_PLAN_OVERRIDE_SCOPE", "A reviewer can only narrow the budget."
            )
        if requested != prev:
            applied.append(f"budget.{name}")
            child["budget"][name] = requested
    for change in changes.slots:
        if not 1 <= change.step_order <= len(child["slots"]):
            raise blocked("ERR_PLAN_OVERRIDE_SCOPE", "Unknown step.")
        slot = child["slots"][change.step_order - 1]
        targets = change.target_block_ids
        if targets is not None:
            retained = [key for key in slot["target_block_ids"] if key in targets]
            if set(retained) != set(targets):
                raise blocked(
                    "ERR_PLAN_OVERRIDE_SCOPE", "Targets must narrow the original slot."
                )
            if retained != slot["target_block_ids"]:
                slot["target_block_ids"] = retained
                applied.append(f"slots.{change.step_order}.target_block_ids")
        cap = change.max_changed_chars
        if cap is not None:
            prior = slot["budget"]["max_changed_chars"]
            if not 0 < cap <= prior:
                raise blocked(
                    "ERR_PLAN_OVERRIDE_SCOPE",
                    "Per-step budget must narrow an active slot.",
                )
            if cap != prior:
                slot["budget"]["max_changed_chars"] = cap
                slot["budget"]["max_added_chars"] = min(
                    slot["budget"]["max_added_chars"], cap
                )
                applied.append(f"slots.{change.step_order}.budget")
    if not applied:
        raise blocked("ERR_PLAN_OVERRIDE_EMPTY", "Override does not change the plan.")
    child["parent_plan_id"] = child["plan"]["plan_id"]
    child["plan"]["plan_id"] = str(child_id)
    child["plan_revision"] += 1
    child["created_at"] = at.isoformat()
    return finish_archive(child, source), applied


def review(
    db: Connection,
    source: PlanSource,
    now: datetime,
    actor: str,
    request: ReviewRequest,
) -> dict:
    report = source.report
    run = UUID(report["decision_id"])
    latest = plan_repo.latest(db, run)
    if latest is None:
        raise forbidden()
    if (
        latest["plan_id"] != request.plan_id
        or latest["plan_sha256"] != request.expected_plan_hash
    ):
        raise blocked(
            "ERR_PLAN_REVISION_STALE", "Refresh the plan revision before reviewing."
        )
    if any(r["plan_id"] == request.plan_id for r in plan_repo.reviews(db, run)):
        raise blocked(
            "ERR_PLAN_ALREADY_REVIEWED", "This revision has a final review record."
        )
    archive = load_archive(latest, source)
    child_id, child_hash, fields = None, None, []
    if request.changes is not None:
        child_id = uuid4()
        child, fields = restrict(archive, request.changes, source, child_id, now)
        child_hash = digest(child)
        plan_repo.insert_plan(db, child, child_hash)
    values = {
        "plan": request.plan_id,
        "result": child_id,
        "action": request.action,
        "actor": actor,
        "reason": request.reason,
        "fields": fields,
        "mechanism": "human_override" if child_id else None,
    }
    review_id = plan_repo.record_review(db, report, values)
    plan_repo.audit(
        db,
        report,
        actor,
        "WP11_PLAN_REVIEW",
        request.plan_id,
        {
            "decision_id": str(run),
            "review_id": str(review_id),
            "action": request.action,
            "original_plan_id": str(request.plan_id),
            "original_plan_hash": request.expected_plan_hash,
            "resulting_plan_id": str(child_id) if child_id else None,
            "resulting_plan_hash": child_hash,
            "resulting_revision": latest["revision"] + bool(child_id),
            "changed_fields": fields,
            "decision_mechanism": values["mechanism"],
            "exploration_prob": None,
        },
    )
    return {"review_id": review_id, "plan_id": child_id or request.plan_id}
