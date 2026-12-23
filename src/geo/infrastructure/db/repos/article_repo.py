"""RLS-scoped source articles and their append-only versions."""

import json
from datetime import UTC, datetime
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.engine import Connection, RowMapping

from geo.application.article_import import PreparedArticle
from geo.application.content_errors import ContentError, forbidden
from geo.application.content_models import ArticleView, ImportView, VersionView
from geo.document_processing.retention import CONTENT_TYPES
from geo.infrastructure.db.repos.project_repo import get_project
from geo.infrastructure.db.repos.retention_repo import (
    insert_record,
    put_record,
    raw_record,
    read_verified,
)
from geo.infrastructure.storage.object_store import ObjectStore

VERSION_COLUMNS = """a.source_article_id, a.portfolio_id AS project_id, a.tenant_id, a.root_family_id,
    v.version_id, v.version_num, v.parent_version_id, v.origin_type AS source_type,
    COALESCE(v.structured_meta->>'title', a.title) AS title,
    v.structured_meta->>'input_format' AS input_format,
    COALESCE(v.structured_meta->>'content_sha256', a.content_sha256) AS content_sha256,
    left(regexp_replace(btrim(COALESCE(v.content_markdown, '')), '[[:space:]]+', ' ', 'g'), 240) AS summary,
    a.created_at, COALESCE(v.created_at, a.created_at) AS updated_at,
    COALESCE((SELECT jsonb_agg(jsonb_build_object(
        'parent_version_id', edge.src_entity_id, 'child_version_id', edge.dst_entity_id,
        'edge_type', edge.relation_type, 'tenant_id', edge.tenant_id, 'created_at', edge.created_at
    )) FROM geo_core.lineage_edges edge WHERE edge.dst_entity_id=v.version_id
        AND edge.relation_type='VERSION_PARENT'), '[]'::jsonb) AS lineage"""
LATEST = """FROM geo_core.source_articles a
    LEFT JOIN LATERAL (
        SELECT version_id, parent_version_id, version_num, origin_type, structured_meta,
            content_markdown, created_at
        FROM geo_core.article_versions
        WHERE source_article_id=a.source_article_id
          AND structured_meta->>'wp12_isolated' IS DISTINCT FROM 'true'
        ORDER BY version_num DESC LIMIT 1
    ) v ON true"""
BY_VERSION = """FROM geo_core.article_versions v
    JOIN geo_core.source_articles a ON a.source_article_id=v.source_article_id"""
AUTHORIZED_VERSION = """NOT EXISTS (
    SELECT 1 FROM geo_core.restricted_material_versions rv
    WHERE rv.tenant_id=a.tenant_id AND rv.version_id=v.version_id)"""


def list_articles(
    db: Connection, project_id: UUID | None, limit: int, offset: int
) -> list[ArticleView]:
    if project_id is not None:
        get_project(db, project_id)
    rows = db.execute(
        text(f"""SELECT {VERSION_COLUMNS} {LATEST}
             WHERE (CAST(:project_id AS uuid) IS NULL OR a.portfolio_id=:project_id)
               AND {AUTHORIZED_VERSION}
             ORDER BY a.created_at DESC, a.source_article_id LIMIT :limit OFFSET :offset"""),
        {"project_id": project_id, "limit": limit, "offset": offset},
    ).mappings()
    return [ArticleView.model_validate(dict(row)) for row in rows]


def get_article(db: Connection, article_id: UUID) -> ArticleView:
    row = (
        db.execute(
            text(
                f"SELECT {VERSION_COLUMNS} {LATEST} WHERE a.source_article_id=:article_id AND {AUTHORIZED_VERSION}"
            ),
            {"article_id": article_id},
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise forbidden()
    return ArticleView.model_validate(dict(row))


def get_version(
    db: Connection, version_id: UUID, store: ObjectStore | None = None
) -> VersionView:
    return _read_version(db, version_id, store, isolated=False)


def _read_version(
    db: Connection, version_id: UUID, store: ObjectStore | None, *, isolated: bool
) -> VersionView:
    # Separate fixed policy branches. Public get_version always selects the ordinary branch.
    predicate = (
        "v.origin_type='system_generated' AND v.structured_meta->>'wp12_isolated'='true'"
        if isolated
        else "v.structured_meta->>'wp12_isolated' IS DISTINCT FROM 'true'"
    )
    row = (
        db.execute(
            text(f"""SELECT {VERSION_COLUMNS}, v.content_markdown,
             v.structured_meta->>'raw_content' AS raw_content,
             COALESCE(v.structured_meta->>'raw_body_uri', a.raw_body_uri) AS raw_body_uri,
             COALESCE(v.structured_meta->>'raw_html_uri', a.raw_html_uri) AS raw_html_uri
             {BY_VERSION} WHERE v.version_id=:version_id AND {AUTHORIZED_VERSION}
               AND {predicate}"""),
            {"version_id": version_id},
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise forbidden()
    data = dict(row)
    if store is not None and (record := raw_record(db, version_id)) is not None:
        data["raw_content"] = read_verified(store, record).decode("utf-8")
    return VersionView.model_validate(data)


def _known_content(db: Connection, digest: str) -> RowMapping | None:
    return (
        db.execute(
            text(f"""SELECT {VERSION_COLUMNS} {BY_VERSION}
             WHERE (v.structured_meta->>'content_sha256'=:digest
                 OR (v.version_num=0 AND a.content_sha256=:digest))
               AND v.structured_meta->>'wp12_isolated' IS DISTINCT FROM 'true'
             ORDER BY v.created_at, v.version_id LIMIT 1"""),
            {"digest": digest},
        )
        .mappings()
        .one_or_none()
    )


def import_article(
    db: Connection, tenant_id: UUID, prepared: PreparedArticle, store: ObjectStore
) -> ImportView:
    request = prepared.request
    get_project(db, request.project_id)
    if db.scalar(
        text("""
        SELECT EXISTS(SELECT 1 FROM geo_core.client_materials m
          JOIN geo_core.restricted_material_versions rv ON rv.version_id=m.article_version_id AND rv.tenant_id=m.tenant_id
          WHERE m.tenant_id=:tenant AND m.sha256_hash=:digest)
    """),
        {"tenant": tenant_id, "digest": prepared.content_sha256},
    ):
        raise forbidden()
    # Serialize content/version decisions per tenant within the transaction.
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key, 0))"),
        {"key": f"geo.wp04.articles:{tenant_id}"},
    )
    current = None
    if request.article_id is not None:
        current = get_article(db, request.article_id)
        if current.project_id != request.project_id:
            raise forbidden()
    if request.parent_version_id is not None:
        parent = get_version(db, request.parent_version_id)
        if parent.source_article_id != request.article_id:
            raise forbidden()

    known = _known_content(db, prepared.content_sha256)
    if known is not None:
        get_version(db, known["version_id"])
        if (
            current is not None
            and known["source_article_id"] != current.source_article_id
        ):
            raise ContentError(
                409, "ERR_SCHEMA_INVALID", "Content already belongs to another article."
            )
        retained = raw_record(db, known["version_id"])
        if retained is not None:
            read_verified(store, retained)
        return ImportView(
            article=ArticleView.model_validate(dict(known)), deduplicated=True
        )
    if current is None:
        existing_source = db.scalar(
            text(
                "SELECT source_article_id FROM geo_core.source_articles WHERE content_sha256=:digest"
            ),
            {"digest": prepared.content_sha256},
        )
        if existing_source is not None:
            current = get_article(db, existing_source)
            if current.project_id != request.project_id:
                return ImportView(article=current, deduplicated=True)
    if (
        request.parent_version_id is not None
        and current is not None
        and current.version_id != request.parent_version_id
    ):
        raise ContentError(
            409, "ERR_SCHEMA_INVALID", "Parent must be the current version."
        )

    version_id = uuid4()
    # Reserve the original row and family in the same database transaction.
    # Its URI is deterministic from the selected storage backend.
    article_id = current.source_article_id if current is not None else uuid4()
    family_id = current.root_family_id if current is not None else uuid4()
    version_num = 0
    if current is not None:
        version_num = db.scalar(
            text(
                "SELECT COALESCE(max(version_num),-1)+1 FROM geo_core.article_versions WHERE source_article_id=:article"
            ),
            {"article": current.source_article_id},
        )
    identity = current or ArticleView(
        source_article_id=article_id,
        project_id=request.project_id,
        tenant_id=tenant_id,
        root_family_id=family_id,
        version_id=None,
        version_num=None,
        parent_version_id=None,
        title=request.title,
        summary="",
        content_sha256=prepared.content_sha256,
        source_type=None,
        input_format=request.input_format,
        created_at=datetime.now(UTC),
        updated_at=datetime.now(UTC),
    )
    record = put_record(
        store,
        identity,
        version_id,
        version_num + 1,
        request.input_format,
        request.content.encode("utf-8"),
        CONTENT_TYPES[request.input_format],
    )
    uri = record.raw_object_uri
    if current is None:
        article_id = db.scalar(
            text("""INSERT INTO geo_core.source_articles
                 (source_article_id, root_family_id, tenant_id, portfolio_id, title, raw_body_uri, raw_html_uri, content_sha256)
                 VALUES (:article, :family, :tenant, :project, :title, :uri, :uri, :digest) RETURNING source_article_id"""),
            {
                "tenant": tenant_id,
                "article": article_id,
                "family": family_id,
                "project": request.project_id,
                "title": request.title,
                "uri": uri,
                "digest": prepared.content_sha256,
            },
        )
    else:
        article_id = current.source_article_id

    parent_id = current.version_id if current is not None else None
    if (
        current is not None
        and parent_id is None
        and current.content_sha256 != prepared.content_sha256
    ):
        raise ContentError(
            409,
            "ERR_SCHEMA_INVALID",
            "The existing source must first receive its original version.",
        )
    db.execute(
        text("""INSERT INTO geo_core.article_versions
             (version_id, tenant_id, source_article_id, parent_version_id, origin_type, version_num,
              content_markdown, structured_meta)
             VALUES (:id, :tenant, :article, :parent, :origin, :number, :content, CAST(:metadata AS jsonb))"""),
        {
            "id": version_id,
            "tenant": tenant_id,
            "article": article_id,
            "parent": parent_id,
            "origin": "human_original" if parent_id is None else "human_edited",
            "number": version_num,
            "content": prepared.content_markdown,
            "metadata": json.dumps(
                {
                    "content_sha256": prepared.content_sha256,
                    "title": request.title,
                    "input_format": request.input_format,
                    "retention_schema": "1",
                    "raw_body_uri": uri,
                    "raw_html_uri": uri,
                }
            ),
        },
    )
    insert_record(db, record)
    return ImportView(article=get_article(db, article_id), deduplicated=False)
