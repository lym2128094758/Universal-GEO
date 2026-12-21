"""Authenticated article diagnosis and replay-safe persistence."""

from datetime import datetime
from uuid import UUID, uuid4

from fastapi import APIRouter
from fastapi.responses import JSONResponse
from pydantic import RootModel

from geo.api.content_dependencies import Database, IdempotencyKey, Tenant
from geo.api.routes.articles import Store
from geo.application.article_diagnosis import (
    DiagnosisRequest,
    decision_now,
    diagnose,
    facts_at,
    source_version,
    write_snapshot,
)
from geo.application.content_errors import ContentError
from geo.infrastructure.db.repos.idempotency import replayable_write
from geo.infrastructure.storage.object_store import StorageError

router = APIRouter(tags=["diagnosis"])


@router.post("/articles/{article_id}/diagnose")
def diagnose_article(
    article_id: UUID,
    payload: DiagnosisRequest,
    db: Database,
    tenant_id: Tenant,
    store: Store,
    request_key: IdempotencyKey,
) -> JSONResponse:
    if payload.decided_at is not None:
        raise ContentError(
            403,
            "ERR_TENANT_FORBIDDEN",
            "Historical replay requires a trusted internal caller.",
        )
    source_version(db, article_id, payload)

    def write() -> tuple[int, RootModel]:
        cutoff = decision_now(db)
        try:
            report = diagnose(db, store, article_id, payload, decided_at=cutoff)
        except (ContentError, StorageError, ValueError, RecursionError) as exc:
            code = exc.code if isinstance(exc, ContentError) else "ERR_GATE_BLOCKED"
            status = exc.status if isinstance(exc, ContentError) else 409
            failure = {
                "diagnosis_id": uuid4(),
                "trace_id": uuid4(),
                "decided_at": cutoff,
                "code": code,
                "message": "Article diagnosis could not complete.",
            }
            write_snapshot(db, tenant_id, article_id, payload, failure, failed=True)
            return status, RootModel(failure)
        write_snapshot(db, tenant_id, article_id, payload, report)
        return 200, RootModel(report)

    status, body = replayable_write(
        db, tenant_id, f"diagnose:{article_id}", request_key, payload, write
    )
    if status == 200:
        # Current authorization applies to historical and idempotently replayed evidence.
        source_version(db, article_id, payload)
        if body["evidence_references"]:
            cutoff = datetime.fromisoformat(body["decided_at"])
            allowed = {
                str(row["claim_id"]) for row in facts_at(db, payload.project_id, cutoff)
            }
            if any(
                ref["claim_id"] not in allowed for ref in body["evidence_references"]
            ):
                raise ContentError(
                    409,
                    "ERR_GATE_BLOCKED",
                    "Diagnosis evidence is no longer authorized.",
                )
    return JSONResponse(body, status_code=status)
