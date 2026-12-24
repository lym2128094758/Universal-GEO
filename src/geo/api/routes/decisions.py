"""Authenticated decision acceptance, explanation and replay."""

from uuid import UUID, uuid4

from fastapi import APIRouter, BackgroundTasks, Request
from fastapi.responses import JSONResponse, Response
from pydantic import AwareDatetime, RootModel
from sqlalchemy import text

from geo.api.content_dependencies import Database, IdempotencyKey, Tenant
from geo.api.routes.articles import object_store
from geo.api.routes.plans import ReviewToken, reviewer
from geo.application.content_errors import ContentError, forbidden
from geo.application.decision_export import export_decision
from geo.application.decision_worker import work_on_decision
from geo.decision.models import DecisionRequest
from geo.decision.scheme_zero import authorize_replay, replay
from geo.infrastructure.db.repos.article_repo import get_version
from geo.infrastructure.db.repos.decision_repo import enqueue, get_run, get_ticket
from geo.infrastructure.db.repos.idempotency import replayable_write

router = APIRouter(prefix="/optimization-runs", tags=["decisions"])


@router.post("", status_code=202)
def create_decision(
    payload: DecisionRequest,
    request: Request,
    background: BackgroundTasks,
    db: Database,
    tenant_id: Tenant,
    request_key: IdempotencyKey,
    token: ReviewToken = None,
) -> JSONResponse:
    if payload.optimization_mode is not None:
        from geo.api.routes.generation import _permit

        _permit(request, tenant_id, payload.project_id, token, object_store(tenant_id))
        if payload.optimization_mode == "KNOWLEDGE_ENHANCED" and (
            tenant_id,
            payload.project_id,
        ) not in getattr(request.app.state, "wp12_exec001_projects", ()):
            raise ContentError(
                409, "ERR_OPTIMIZATION_PROFILE_UNAVAILABLE", "Profile is reserved."
            )
        if payload.optimization_mode == "SOURCE_SEMANTIC" and (
            (tenant_id, payload.project_id)
            not in getattr(request.app.state, "wp12_semantic_mock_projects", ())
        ):
            raise forbidden()
        if payload.optimization_mode == "SOURCE_OPEN_R1" and (
            tenant_id,
            payload.project_id,
        ) not in getattr(request.app.state, "wp12_open_r1_projects", ()):
            raise forbidden()
        if payload.semantic_legacy_replay and not getattr(
            request.app.state, "wp12_semantic_legacy_replay", False
        ):
            raise forbidden()
        if payload.simulation_context is not None:
            raise ContentError(
                409,
                "ERR_OPTIMIZATION_PROFILE_UNAVAILABLE",
                "Profile uses retained evidence.",
            )
    article = get_version(db, payload.article_version_id)
    if (article.tenant_id, article.project_id) != (tenant_id, payload.project_id):
        raise forbidden()

    def accept() -> tuple[int, RootModel]:
        valid = db.scalar(
            text("""
            SELECT EXISTS(SELECT 1 FROM geo_core.article_diagnoses WHERE diagnosis_id=:id
                AND tenant_id=:tenant AND article_version_id=:version AND diagnosis_status='completed')
        """),
            {
                "id": payload.feature_snapshot_id,
                "tenant": tenant_id,
                "version": payload.article_version_id,
            },
        )
        if not valid:
            raise ContentError(
                409,
                "ERR_FEATURE_SNAPSHOT_UNAVAILABLE",
                "Feature snapshot is unavailable.",
            )
        run, trace = uuid4(), uuid4()
        enqueue(db, tenant_id, run, trace, article.source_article_id, payload)
        return 202, RootModel({"run_id": run, "trace_id": trace, "status": "QUEUED"})

    status, body = replayable_write(
        db, tenant_id, "wp10:create", request_key, payload, accept
    )
    run = UUID(body["run_id"])
    ticket = get_ticket(db, tenant_id, run)
    if ticket["status"] == "QUEUED":
        background.add_task(
            work_on_decision,
            getattr(request.app.state, "content_engine", None),
            tenant_id,
            run,
        )
    elif ticket["status"] == "DECIDED":
        authorize_replay(db, tenant_id, get_run(db, tenant_id, run))
    return JSONResponse(
        body,
        status_code=status,
        headers={"Location": f"/optimization-runs/{run}"},
        background=background,
    )


@router.get("/{run_id}")
def decision_result(run_id: UUID, db: Database, tenant_id: Tenant) -> dict:
    ticket = get_ticket(db, tenant_id, run_id)
    article = get_version(db, ticket["article_version_id"])
    if article.project_id != ticket["project_id"]:
        raise forbidden()
    if ticket["status"] != "DECIDED":
        return {
            "run_id": run_id,
            "trace_id": ticket["trace_id"],
            "status": ticket["status"],
            "code": ticket["error_code"],
        }
    record = get_run(db, tenant_id, run_id)
    authorize_replay(db, tenant_id, record)
    return record


def _completed(run_id: UUID, db: Database, tenant_id: Tenant) -> dict:
    record = decision_result(run_id, db, tenant_id)
    if "decision_id" not in record:
        raise ContentError(
            409, "ERR_DECISION_NOT_READY", "Decision result is unavailable."
        )
    return record


@router.get("/{run_id}/explanation")
def decision_explanation(run_id: UUID, db: Database, tenant_id: Tenant) -> dict:
    record = _completed(run_id, db, tenant_id)
    return {
        name: record[name]
        for name in (
            "decision_id",
            "trace_id",
            "action",
            "reason",
            "stages",
            "score_breakdown",
            "constraint_snapshot",
            "candidate_strategy_pool",
            "unselected_strategies",
            "blocking_reasons",
        )
    }


@router.post("/{run_id}/replay")
def decision_replay(
    run_id: UUID, db: Database, tenant_id: Tenant, request_key: IdempotencyKey
) -> dict:
    return replay(_completed(run_id, db, tenant_id))


@router.get("/{run_id}/learning-record")
def learning_record(
    run_id: UUID,
    project_id: UUID,
    cutoff: AwareDatetime,
    request: Request,
    db: Database,
    tenant_id: Tenant,
    token: ReviewToken = None,
) -> Response:
    if (tenant_id, project_id) not in getattr(
        request.app.state, "geo_learning_export_projects", ()
    ):
        raise forbidden()
    reviewer(tenant_id, project_id, token)
    return Response(
        export_decision(db, tenant_id, project_id, run_id, cutoff),
        media_type="application/x-ndjson",
        headers={"Cache-Control": "no-store"},
    )
