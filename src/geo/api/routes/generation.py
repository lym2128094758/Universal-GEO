"""Project-gated offline preview. Production generation remains closed."""

from dataclasses import asdict
from uuid import UUID

from fastapi import APIRouter, Request
from fastapi.responses import JSONResponse
from sqlalchemy import text

from geo.api.content_dependencies import Database, IdempotencyKey, Tenant
from geo.api.routes.articles import Store
from geo.api.routes.plans import ReviewToken, reviewer
from geo.application.content_errors import ContentError, forbidden
from geo.application.edit_preflight import PreviewMode, assess, checked_source
from geo.application.generate_article import generate
from geo.application.plan_review import current_source, load_archive
from geo.document_processing.ir import PASTE_PARSER_VERSION
from geo.document_processing.source_relations import analyze_relations, render_preview
from geo.generation.diff import markdown_diff
from geo.generation.exec001_source import PROFILE as EXEC001_PROFILE
from geo.generation.executor_registry import inventory
from geo.generation.external_dispatch import external_gateway
from geo.generation.generation_models import GenerateRequest
from geo.generation.patch_engine import PatchBook, fail, parse_source, reproduce
from geo.generation.semantic_templates import POLICY as SEMANTIC_POLICY
from geo.generation.semantic_templates import PROFILES as SEMANTIC_PROFILES
from geo.generation.source_preserving import preview_heading
from geo.infrastructure.db.repos import generation_repo, plan_repo
from geo.infrastructure.db.repos.retention_repo import raw_record, read_verified
from geo.infrastructure.storage.object_store import ObjectStore

router = APIRouter(tags=["isolated generation"])


def _permit(
    request: Request, tenant: UUID, project: UUID, token: str | None, store: ObjectStore
) -> str:
    from geo.infrastructure.storage.local_store import LocalStore

    projects = getattr(request.app.state, "wp12_isolated_projects", ())
    if (tenant, project) not in projects or type(store) is not LocalStore:
        raise forbidden()
    return reviewer(tenant, project, token)


@router.post("/optimization-runs/{run_id}/generate")
def generate_preview(
    run_id: UUID,
    payload: GenerateRequest,
    request: Request,
    db: Database,
    tenant: Tenant,
    store: Store,
    key: IdempotencyKey,
    token: ReviewToken = None,
):
    actor = _permit(request, tenant, payload.project_id, token, store)
    report = plan_repo.scope(
        db, tenant=tenant, project=payload.project_id, run=run_id, writing=True
    )
    if report.get("operation_profile") in SEMANTIC_PROFILES and (
        tenant,
        payload.project_id,
    ) not in getattr(request.app.state, "wp12_semantic_mock_projects", ()):
        raise forbidden()
    if report.get("operation_profile") == EXEC001_PROFILE and (
        tenant,
        payload.project_id,
    ) not in getattr(request.app.state, "wp12_exec001_projects", ()):
        raise forbidden()
    provider_factory = getattr(request.app.state, "wp12_mock_provider_factory", None)
    gateway = None
    if payload.external_material_id is not None:
        if report.get("operation_profile") != SEMANTIC_POLICY:
            raise forbidden()
        try:
            gateway = external_gateway(db.engine, tenant, payload.project_id)
        except (OSError, ValueError):
            raise forbidden() from None
    result = generate(
        db,
        store,
        tenant,
        report,
        payload,
        key,
        actor,
        provider_factory,
        external=gateway,
    )
    if result["status"] == "FAILED":
        return JSONResponse(
            status_code=409,
            content={
                "code": result["failure_reason"],
                "message": "Isolated generation failed validation.",
                "trace_id": result["trace_id"],
                "generation_id": result["run_id"],
            },
        )
    return result


@router.get("/article-versions/{version_id}/diff")
def generation_diff(
    version_id: UUID,
    project_id: UUID,
    request: Request,
    db: Database,
    tenant: Tenant,
    store: Store,
    token: ReviewToken = None,
):
    _permit(request, tenant, project_id, token, store)
    db.execute(
        text("SELECT set_config('geo.wp11_project_id',:project,true)"),
        {"project": str(project_id)},
    )
    receipt = generation_repo.candidate_receipt(db, version_id)
    if receipt is None:
        raise forbidden()
    report = plan_repo.scope(
        db,
        tenant=tenant,
        project=project_id,
        run=UUID(receipt["decision_id"]),
        writing=False,
    )
    source, _ = current_source(db, store, tenant, report)
    plan = plan_repo.revision(
        db, UUID(receipt["decision_id"]), UUID(receipt["plan_id"])
    )
    before = raw_record(db, UUID(receipt["article_version_id"]))
    after = raw_record(db, version_id)
    if before is None or after is None or plan is None:
        raise forbidden()
    archive = load_archive(plan, source)
    original = read_verified(store, before)
    candidate = read_verified(store, after)
    ir = parse_source(original, before, archive)
    book = PatchBook(original, ir, archive, UUID(receipt["run_id"]))
    if reproduce(book, receipt["patches"]) != candidate:
        raise fail(
            "ERR_GENERATION_PATCH_STALE",
            "The candidate cannot be rebuilt from its archive.",
        )
    return {
        "receipt": receipt,
        "patches": receipt["patches"],
        "markdown_diff": markdown_diff(receipt["patches"]),
        "before": original.decode(),
        "after": candidate.decode(),
    }


@router.get("/generation-executors")
def executor_inventory(db: Database) -> list[dict]:
    rows = list(
        db.scalars(
            text(
                "SELECT definition FROM geo_core.strategy_operations ORDER BY operation_id"
            )
        )
    )
    return [
        asdict(spec) | {"availability_status": spec.availability_status}
        for spec in inventory(rows)
    ]


@router.get("/optimization-runs/{run_id}/edit-preflight")
def edit_preflight(
    run_id: UUID,
    project_id: UUID,
    operation_id: str,
    mode: PreviewMode,
    request: Request,
    db: Database,
    tenant: Tenant,
    store: Store,
    block_id: UUID | None = None,
    token: ReviewToken = None,
):
    _permit(request, tenant, project_id, token, store)
    report = plan_repo.scope(
        db, tenant=tenant, project=project_id, run=run_id, writing=False
    )
    source, record, raw = checked_source(db, store, tenant, report)
    assessment = assess(source, mode=mode, operation_id=operation_id, block_id=block_id)
    if mode != "SOURCE_PRESERVING" or operation_id != "OP_11A":
        return assessment
    try:
        shadow = _preview_bound_heading(source, record, raw)
    except ContentError as exc:
        return assessment | {"reasons": [exc.code]}
    target = shadow["patch"]["block_id"]
    if block_id is not None and str(block_id) != target:
        return assessment | {
            "target_located": False,
            "reasons": ["ERR_GENERATION_TARGET_FORBIDDEN"],
        }
    return assessment | {
        "target_located": True,
        "target_block_id": target,
        "operation_executable": True,
        "execution_scope": "ISOLATED_SHADOW",
        "reasons": [],
    }


@router.get("/optimization-runs/{run_id}/shadow-heading")
def shadow_heading(
    run_id: UUID,
    project_id: UUID,
    request: Request,
    db: Database,
    tenant: Tenant,
    store: Store,
    token: ReviewToken = None,
):
    _permit(request, tenant, project_id, token, store)
    report = plan_repo.scope(
        db, tenant=tenant, project=project_id, run=run_id, writing=False
    )
    source, record, raw = checked_source(db, store, tenant, report)
    return _preview_bound_heading(source, record, raw)


def _preview_bound_heading(source, record, raw):
    report = source.report
    if (
        report["mode"] != "OFFLINE_SIMULATION"
        or report["action"] != "ADJUST_ORG"
        or "OP_11A" not in source.operations
    ):
        raise fail(
            "ERR_PREVIEW_NOT_ELIGIBLE",
            "A selected, eligible heading operation is required.",
        )
    max_changes = source.original_chars * report["budget_snapshot"]["edit"] // 10000
    ir = parse_source(raw, record, {"blocks": source.blocks})
    return preview_heading(raw, ir, source.blocks, max_changes) | {
        "mode": "SOURCE_PRESERVING",
        "execution_scope": "ISOLATED_SHADOW",
    }


@router.get("/optimization-runs/{run_id}/source-structure-preview")
def source_structure_preview(
    run_id: UUID,
    project_id: UUID,
    request: Request,
    db: Database,
    tenant: Tenant,
    store: Store,
    token: ReviewToken = None,
):
    _permit(request, tenant, project_id, token, store)
    report = plan_repo.scope(
        db, tenant=tenant, project=project_id, run=run_id, writing=False
    )
    if report["mode"] != "OFFLINE_SIMULATION" or report["action"] in {
        "HOLD_PUBLISH",
        "REJECT_UNRECOVERABLE",
    }:
        raise fail(
            "ERR_PREVIEW_NOT_ELIGIBLE", "The source is held or outside isolation."
        )
    source, record, raw = checked_source(db, store, tenant, report)
    ir = parse_source(raw, record, {"parser_version": PASTE_PARSER_VERSION})
    if {str(block.block_id) for block in ir.blocks} != {
        b["block_id"] for b in source.blocks
    }:
        raise fail(
            "ERR_PREVIEW_SOURCE_PROFILE",
            "The decision must bind a paste-parser snapshot.",
        )
    if ir.input_format not in {"markdown", "text"}:
        raise fail(
            "ERR_PREVIEW_SOURCE_PROFILE", "This display accepts Markdown or text."
        )
    relations = analyze_relations(raw, ir)
    frozen = frozenset(b["block_id"] for b in source.blocks if b["access"] == "FROZEN")
    return {
        "relations": relations,
        "preview": render_preview(raw, ir, relations, frozen),
        "decision_action": report["action"],
        "execution_eligible": False,
    }
