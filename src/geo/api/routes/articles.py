from typing import Annotated
from uuid import UUID

from fastapi import APIRouter, Depends, Query, Request
from fastapi.responses import JSONResponse
from pydantic import ValidationError

from geo.api.content_dependencies import Database, IdempotencyKey, Tenant
from geo.application.article_import import MAX_ARTICLE_BYTES, prepare_article
from geo.application.content_errors import ContentError, invalid
from geo.application.content_models import (
    ArticleImport,
    ArticleView,
    ImportView,
    VersionView,
)
from geo.document_processing.retention import PageSnapshot, SnapshotReceipt
from geo.infrastructure.db.repos import article_repo
from geo.infrastructure.db.repos.idempotency import replayable_write
from geo.infrastructure.db.repos.retention_repo import (
    ancestry,
    raw_record,
    read_verified,
    save_snapshot,
)
from geo.infrastructure.storage.config import open_store
from geo.infrastructure.storage.object_store import ObjectStore

router = APIRouter(tags=["articles"])
RAW_FORMATS = {"text/plain": "text", "text/markdown": "markdown", "text/html": "html"}


def object_store(tenant_id: Tenant) -> ObjectStore:
    return open_store(tenant_id)


Store = Annotated[ObjectStore, Depends(object_store)]


async def article_input(request: Request, tenant_id: Tenant) -> ArticleImport:
    media = request.headers.get("content-type", "").split(";", 1)[0].strip().lower()
    if media != "application/json" and media not in RAW_FORMATS:
        raise invalid("Send JSON, text/plain, text/markdown or text/html.")
    maximum = (
        MAX_ARTICLE_BYTES * 6 + 4096
        if media == "application/json"
        else MAX_ARTICLE_BYTES
    )
    content = bytearray()
    async for chunk in request.stream():
        if len(content) + len(chunk) > maximum:
            raise invalid("Article request exceeds the size limit.")
        content.extend(chunk)
    try:
        if media == "application/json":
            return ArticleImport.model_validate_json(bytes(content))
        return ArticleImport.model_validate(
            {
                **dict(request.query_params),
                "input_format": RAW_FORMATS[media],
                "content": content.decode("utf-8"),
            }
        )
    except (ValidationError, UnicodeError):
        raise invalid() from None


@router.post(
    "/articles/import",
    status_code=201,
    response_model=ImportView,
    responses={200: {"model": ImportView, "description": "Existing content"}},
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                "application/json": {"schema": ArticleImport.model_json_schema()},
                **{media: {"schema": {"type": "string"}} for media in RAW_FORMATS},
            },
        }
    },
)
def import_article(
    payload: Annotated[ArticleImport, Depends(article_input)],
    tenant_id: Tenant,
    db: Database,
    key: IdempotencyKey,
    store: Store,
) -> JSONResponse:
    def write() -> tuple[int, ImportView]:
        result = article_repo.import_article(
            db, tenant_id, prepare_article(payload), store
        )
        return (200 if result.deduplicated else 201), result

    status, body = replayable_write(
        db, tenant_id, "articles.import", key, payload, write
    )
    if version_id := body["article"]["version_id"]:
        article_repo.get_version(db, UUID(version_id))
    return JSONResponse(body, status_code=status)


@router.get("/articles", response_model=list[ArticleView])
def articles(
    db: Database,
    project_id: UUID | None = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 50,
    offset: Annotated[int, Query(ge=0)] = 0,
) -> list[ArticleView]:
    return article_repo.list_articles(db, project_id, limit, offset)


@router.get("/articles/{article_id}", response_model=ArticleView)
def article(article_id: UUID, db: Database) -> ArticleView:
    return article_repo.get_article(db, article_id)


@router.get("/article-versions/{version_id}", response_model=VersionView)
def version(version_id: UUID, db: Database, store: Store) -> VersionView:
    return article_repo.get_version(db, version_id, store)


@router.get("/article-versions/{version_id}/integrity")
def verify_retention(version_id: UUID, db: Database, store: Store) -> dict:
    article_repo.get_version(db, version_id)
    record = raw_record(db, version_id)
    if record is None:
        raise ContentError(
            409, "ERR_GATE_BLOCKED", "The version has no WP05 raw object manifest."
        )
    read_verified(store, record)
    chain = ancestry(db, version_id)
    return {
        "verified": True,
        "root_version_id": chain[0],
        "chain": chain,
        "retention": record,
    }


@router.post(
    "/article-versions/{version_id}/snapshots",
    status_code=201,
    response_model=SnapshotReceipt,
)
def capture_snapshot(
    version_id: UUID,
    snapshot: PageSnapshot,
    tenant_id: Tenant,
    db: Database,
    store: Store,
    key: IdempotencyKey,
) -> JSONResponse:
    article = article_repo.get_version(db, version_id)

    def write() -> tuple[int, SnapshotReceipt]:
        try:
            record = save_snapshot(db, store, article, snapshot)
            return 201, SnapshotReceipt(
                **record.model_dump(),
                snapshot_sha256=record.content_sha256,
                captured_at=snapshot.captured_at,
                source_uri=snapshot.source_uri,
            )
        except UnicodeError:
            raise invalid("Snapshot must be valid UTF-8.") from None

    status, body = replayable_write(
        db, tenant_id, f"versions.snapshot:{version_id}", key, snapshot, write
    )
    return JSONResponse(body, status_code=status)
