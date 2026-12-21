"""WP06-B material and fact endpoints."""

import json
import os
from collections.abc import Callable
from hmac import compare_digest
from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Header
from fastapi.responses import JSONResponse
from pydantic import AwareDatetime, RootModel

from geo.api.content_dependencies import Database, IdempotencyKey, Tenant
from geo.api.routes.articles import Store
from geo.application.content_errors import forbidden
from geo.application.content_models import Input
from geo.application.material_facts import (
    FactInput,
    GradeInput,
    MaterialInput,
    QuickFactInput,
    RevokeInput,
    confirm_fact,
    grade_material,
    query_facts,
    register_material,
    revoke_material,
    submit_fact,
)
from geo.infrastructure.db.repos.idempotency import replayable_write
from geo.infrastructure.db.repos.project_repo import get_project

router = APIRouter(tags=["materials and facts"])


def review_actor(
    tenant: Tenant,
    token: Annotated[str | None, Header(alias="X-GEO-Review-Token")] = None,
) -> str:
    """Resolve one configured local reviewer per tenant. Deployment identity is external."""
    if token is None:
        raise forbidden()
    try:
        entry = json.loads(os.getenv("GEO_DEV_MATERIAL_REVIEWERS", "{}")).get(
            str(tenant), {}
        )
        secret, actor = entry["token"], entry["actor"]
        if (
            isinstance(secret, str)
            and len(secret) >= 32
            and isinstance(actor, str)
            and actor.strip()
            and compare_digest(secret.encode(), token.encode())
        ):
            return actor
    except (AttributeError, KeyError, TypeError, ValueError):
        pass
    raise forbidden()


Reviewer = Annotated[str, Depends(review_actor)]


def _write(
    db: Database,
    tenant: Tenant,
    name: str,
    key: str,
    payload: Input,
    status: int,
    operation: Callable[[], dict],
) -> JSONResponse:
    code, body = replayable_write(
        db, tenant, name, key, payload, lambda: (status, RootModel(operation()))
    )
    return JSONResponse(body, status_code=code)


@router.post("/materials", status_code=201)
def materials(
    payload: MaterialInput,
    db: Database,
    tenant: Tenant,
    store: Store,
    actor: Reviewer,
    key: IdempotencyKey,
) -> JSONResponse:
    return _write(
        db,
        tenant,
        "materials.create",
        key,
        payload,
        201,
        lambda: register_material(db, store, actor, payload),
    )


@router.post("/materials/{material_id}/grade")
def grade(
    material_id: UUID,
    payload: GradeInput,
    db: Database,
    tenant: Tenant,
    actor: Reviewer,
    key: IdempotencyKey,
) -> JSONResponse:
    return _write(
        db,
        tenant,
        f"materials.grade:{material_id}",
        key,
        payload,
        200,
        lambda: grade_material(db, actor, material_id, payload),
    )


@router.post("/materials/{material_id}/revoke")
def revoke(
    material_id: UUID,
    payload: RevokeInput,
    db: Database,
    tenant: Tenant,
    actor: Reviewer,
    key: IdempotencyKey,
) -> JSONResponse:
    return _write(
        db,
        tenant,
        f"materials.revoke:{material_id}",
        key,
        payload,
        200,
        lambda: revoke_material(db, actor, material_id, payload),
    )


@router.get("/facts")
def facts(
    project_id: UUID,
    db: Database,
    valid_at: AwareDatetime | None = None,
    system_at: AwareDatetime | None = None,
) -> list[dict]:
    get_project(db, project_id)
    return query_facts(db, project_id, valid_at, system_at)


@router.post("/facts", status_code=201)
def fact(
    payload: FactInput,
    db: Database,
    tenant: Tenant,
    store: Store,
    actor: Reviewer,
    key: IdempotencyKey,
) -> JSONResponse:
    return _write(
        db,
        tenant,
        "facts.create",
        key,
        payload,
        201,
        lambda: submit_fact(db, store, tenant, actor, payload),
    )


@router.post("/facts/quick-add", status_code=201)
def quick_add(
    payload: QuickFactInput,
    db: Database,
    tenant: Tenant,
    store: Store,
    actor: Reviewer,
    key: IdempotencyKey,
) -> JSONResponse:
    return _write(
        db,
        tenant,
        "facts.quick-add",
        key,
        payload,
        201,
        lambda: submit_fact(db, store, tenant, actor, payload),
    )


@router.post("/facts/{candidate_id}/confirm")
def confirm(
    candidate_id: UUID,
    db: Database,
    tenant: Tenant,
    store: Store,
    actor: Reviewer,
    key: IdempotencyKey,
) -> JSONResponse:
    return _write(
        db,
        tenant,
        f"facts.confirm:{candidate_id}",
        key,
        Input(),
        200,
        lambda: confirm_fact(db, store, actor, candidate_id),
    )
