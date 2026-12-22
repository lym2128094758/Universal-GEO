"""Create, inspect, and review archived plans under a bound project."""

import json
import os
from hmac import compare_digest
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Header
from fastapi.responses import JSONResponse
from pydantic import RootModel

from geo.api.content_dependencies import Database, IdempotencyKey, Tenant
from geo.api.routes.articles import Store
from geo.application import plan_review
from geo.application.content_errors import forbidden
from geo.decision.plan_models import ReviewRequest, ScopedPlan
from geo.infrastructure.db.repos import plan_repo
from geo.infrastructure.db.repos.idempotency import replayable_write

router = APIRouter(prefix="/optimization-runs", tags=["optimization plans"])
ReviewToken = Annotated[str | None, Header(alias="X-GEO-Plan-Review-Token")]


def reviewer(tenant: UUID, project: UUID, token: str | None) -> str:
    """Resolve a local project reviewer without accepting an actor from the body."""
    if not token:
        raise forbidden()
    try:
        configured = json.loads(os.getenv("GEO_DEV_PLAN_REVIEWERS", "{}"))
        matching = [
            record["actor"].strip()
            for record in configured.get(str(tenant), [])
            if isinstance(record["token"], str)
            and len(record["token"]) >= 32
            and compare_digest(record["token"].encode(), token.encode())
            and str(project) in record["project_ids"]
            and isinstance(record["actor"], str)
            and 0 < len(record["actor"].strip()) <= 200
        ]
    except (AttributeError, KeyError, TypeError, ValueError):
        raise forbidden() from None
    if len(matching) != 1:
        raise forbidden()
    return matching[0]


@router.post("/{run_id}/plan", status_code=201)
def create_plan(
    run_id: UUID,
    payload: ScopedPlan,
    db: Database,
    tenant: Tenant,
    store: Store,
    key: IdempotencyKey,
) -> JSONResponse:
    report = plan_repo.scope(
        db, tenant=tenant, project=payload.project_id, run=run_id, writing=True
    )
    source, now = plan_review.current_source(db, store, tenant, report, review=True)

    def write() -> tuple[int, RootModel]:
        code, identifier = plan_review.create(db, source, now)
        return code, RootModel({"plan_id": identifier})

    code, result = replayable_write(
        db, tenant, f"wp11:plan:{run_id}", key, payload, write
    )
    plan_id = UUID(result["plan_id"])
    row = plan_repo.revision(db, run_id, plan_id)
    if row is None:
        raise forbidden()
    current = plan_repo.latest(db, run_id)
    body = plan_review.plan_view(db, row, source, current=plan_id == current["plan_id"])
    return JSONResponse(RootModel(body).model_dump(mode="json"), status_code=code)


@router.get("/{run_id}/plan")
def read_plan(
    run_id: UUID,
    project_id: UUID,
    db: Database,
    tenant: Tenant,
    store: Store,
    plan_id: UUID | None = None,
) -> dict:
    report = plan_repo.scope(
        db, tenant=tenant, project=project_id, run=run_id, writing=False
    )
    source, _ = plan_review.current_source(db, store, tenant, report)
    current = plan_repo.latest(db, run_id)
    row = plan_repo.revision(db, run_id, plan_id) if plan_id else current
    if row is None or current is None:
        raise forbidden()
    return plan_review.plan_view(
        db, row, source, current=row["plan_id"] == current["plan_id"]
    )


@router.get("/{run_id}/plan/versions")
def plan_versions(
    run_id: UUID, project_id: UUID, db: Database, tenant: Tenant, store: Store
) -> list[dict]:
    report = plan_repo.scope(
        db, tenant=tenant, project=project_id, run=run_id, writing=False
    )
    plan_review.current_source(db, store, tenant, report)
    return plan_repo.history(db, run_id)


@router.get("/{run_id}/plan/reviews")
def plan_reviews(
    run_id: UUID,
    project_id: UUID,
    db: Database,
    tenant: Tenant,
    store: Store,
    token: ReviewToken = None,
) -> list[dict]:
    reviewer(tenant, project_id, token)
    report = plan_repo.scope(
        db, tenant=tenant, project=project_id, run=run_id, writing=False
    )
    plan_review.current_source(db, store, tenant, report)
    return plan_repo.reviews(db, run_id)


@router.get("/{run_id}/plan/diff")
def plan_diff(
    run_id: UUID,
    project_id: UUID,
    plan_id: UUID,
    db: Database,
    tenant: Tenant,
    store: Store,
) -> dict:
    report = plan_repo.scope(
        db, tenant=tenant, project=project_id, run=run_id, writing=False
    )
    source, _ = plan_review.current_source(db, store, tenant, report)
    after = plan_repo.revision(db, run_id, plan_id)
    if after is None or after["parent_plan_id"] is None:
        raise forbidden()
    before = plan_repo.revision(db, run_id, after["parent_plan_id"])
    if before is None:
        raise forbidden()
    left = plan_review.load_archive(before, source)
    right = plan_review.load_archive(after, source)
    keys = ("plan", "slots", "budget", "estimated_reservations")
    return {
        "parent_plan_id": before["plan_id"],
        "parent_plan_hash": before["plan_sha256"],
        "plan_id": after["plan_id"],
        "plan_hash": after["plan_sha256"],
        "before": {k: left[k] for k in keys},
        "after": {k: right[k] for k in keys},
    }


@router.post("/{run_id}/approve-plan")
def review_plan(
    run_id: UUID,
    payload: ReviewRequest,
    db: Database,
    tenant: Tenant,
    store: Store,
    key: IdempotencyKey,
    token: ReviewToken = None,
) -> dict:
    actor = reviewer(tenant, payload.project_id, token)
    report = plan_repo.scope(
        db, tenant=tenant, project=payload.project_id, run=run_id, writing=True
    )
    source, now = plan_review.current_source(db, store, tenant, report, review=True)
    _, result = replayable_write(
        db,
        tenant,
        f"wp11:review:{run_id}:{actor}",
        key,
        payload,
        lambda: (200, RootModel(plan_review.review(db, source, now, actor, payload))),
    )
    row = plan_repo.revision(db, run_id, UUID(result["plan_id"]))
    current = plan_repo.latest(db, run_id)
    if row is None or current is None:
        raise forbidden()
    return result | {
        "result": plan_review.plan_view(
            db, row, source, current=row["plan_id"] == current["plan_id"]
        )
    }
