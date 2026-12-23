"""Tenant-scoped deterministic verification of retained candidates."""

from uuid import UUID

from fastapi import APIRouter, Request
from pydantic import BaseModel, ConfigDict

from geo.api.content_dependencies import Database, IdempotencyKey, Tenant
from geo.api.routes.articles import Store
from geo.api.routes.generation import _permit
from geo.api.routes.plans import ReviewToken
from geo.application import verify_candidate
from geo.application.content_errors import forbidden
from geo.application.plan_review import current_source
from geo.generation.exec001_source import PROFILE as EXEC001_PROFILE
from geo.verification.verification_result import Mode

router = APIRouter(tags=["candidate verification"])


class VerifyRequest(BaseModel):
    model_config = ConfigDict(extra="forbid")
    project_id: UUID
    mode: Mode = "OFFLINE_RESEARCH"


@router.post("/article-versions/{version_id}/verify")
def verify_version(
    version_id: UUID,
    payload: VerifyRequest,
    request: Request,
    db: Database,
    tenant: Tenant,
    store: Store,
    key: IdempotencyKey,
    token: ReviewToken = None,
):
    actor = _permit(request, tenant, payload.project_id, token, store)
    report, receipt = verify_candidate.scope(
        db, tenant, payload.project_id, version_id, writing=True
    )
    if report.get("operation_profile") == EXEC001_PROFILE and (
        tenant,
        payload.project_id,
    ) not in getattr(request.app.state, "wp12_exec001_projects", ()):
        raise forbidden()
    return verify_candidate.verify(
        db, store, tenant, report, receipt, key, payload.mode, actor
    )


@router.get("/article-versions/{version_id}/verification-reports")
def reports(
    version_id: UUID,
    project_id: UUID,
    request: Request,
    db: Database,
    tenant: Tenant,
    store: Store,
    token: ReviewToken = None,
):
    _permit(request, tenant, project_id, token, store)
    report, _ = verify_candidate.scope(
        db, tenant, project_id, version_id, writing=False
    )
    if report.get("operation_profile") == EXEC001_PROFILE and (
        tenant,
        project_id,
    ) not in getattr(request.app.state, "wp12_exec001_projects", ()):
        raise forbidden()
    current_source(db, store, tenant, report)
    return verify_candidate.history(db, version_id)
