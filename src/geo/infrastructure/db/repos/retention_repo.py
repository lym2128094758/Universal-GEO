"""Verify ancestry and persist byte-level retention manifests."""

import json
from base64 import b32encode
from datetime import UTC
from hashlib import sha256
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection

from geo.application.content_models import ArticleView, InputFormat
from geo.document_processing.retention import P0Record, PageSnapshot
from geo.infrastructure.storage.object_store import ObjectKey, ObjectStore, StorageError


def ancestry(db: Connection, version_id: UUID) -> list[UUID]:
    rows = db.execute(
        text("""
        WITH RECURSIVE chain AS (
            SELECT version_id, parent_version_id, version_num, source_article_id, tenant_id
            FROM geo_core.article_versions WHERE version_id=:id
            UNION ALL
            SELECT p.version_id, p.parent_version_id, p.version_num, p.source_article_id, p.tenant_id
            FROM geo_core.article_versions p JOIN chain c
              ON p.version_id=c.parent_version_id AND p.version_num<c.version_num
             AND p.tenant_id=c.tenant_id AND p.source_article_id=c.source_article_id
        )
        SELECT version_id, parent_version_id, version_num FROM chain ORDER BY version_num
    """),
        {"id": version_id},
    ).all()
    if not rows or rows[0].parent_version_id is not None or rows[0].version_num != 0:
        raise StorageError("Article version cannot be traced to its root.")
    return [row.version_id for row in rows]


def put_record(
    store: ObjectStore,
    article: ArticleView,
    version_id: UUID,
    version_num: int,
    input_format: InputFormat,
    data: bytes,
    content_type: str,
    *,
    snapshot: bool = False,
) -> P0Record:
    digest = sha256(data).hexdigest()
    snapshot_key = (
        b32encode(sha256(version_id.bytes + data).digest()).decode().rstrip("=").lower()
    )
    name = f"snapshot-{snapshot_key}" if snapshot else f"{version_id}-raw"
    key = ObjectKey(article.tenant_id, article.root_family_id, name)
    info = store.put_bytes(key, data, content_type)
    record = P0Record(
        tenant_id=article.tenant_id,
        source_article_id=article.source_article_id,
        article_version_id=version_id,
        root_family_id=article.root_family_id,
        version_num=version_num,
        input_format=input_format,
        object_kind="snapshot" if snapshot else "raw",
        object_name=name,
        content_type=content_type,
        content_sha256=digest,
        raw_object_uri=info.uri,
        raw_content_length=len(data),
        created_at=info.created_at,
        object_version=info.version,
    )
    record.verify(store.head(key), store.get_bytes(key))
    return record


def insert_record(db: Connection, record: P0Record) -> None:
    ancestry(db, record.article_version_id)
    db.execute(
        text("""
        INSERT INTO geo_core.retained_article_objects (
            tenant_id,source_article_id,article_version_id,root_family_id,version_num,input_format,
            object_kind,object_name,content_type,content_sha256,raw_object_uri,raw_content_length,
            created_at,object_version
        ) VALUES (
            :tenant_id,:source_article_id,:article_version_id,:root_family_id,:version_num,:input_format,
            :object_kind,:object_name,:content_type,:content_sha256,:raw_object_uri,:raw_content_length,
            :created_at,:object_version
        ) ON CONFLICT (article_version_id,object_kind,content_sha256) DO NOTHING
    """),
        record.model_dump(),
    )


def raw_record(db: Connection, version_id: UUID) -> P0Record | None:
    row = (
        db.execute(
            text("""
        SELECT * FROM geo_core.retained_article_objects
        WHERE article_version_id=:id AND object_kind='raw'
    """),
            {"id": version_id},
        )
        .mappings()
        .one_or_none()
    )
    return P0Record.model_validate(dict(row)) if row is not None else None


def read_verified(store: ObjectStore, record: P0Record) -> bytes:
    key = record.object_key()
    content = store.get_bytes(key)
    record.verify(store.head(key), content)
    return content


def save_snapshot(
    db: Connection,
    store: ObjectStore,
    article: ArticleView,
    snapshot: PageSnapshot,
) -> P0Record:
    if article.version_id is None or article.version_num is None:
        raise StorageError("Snapshot requires an existing article version.")
    body = snapshot.model_dump(mode="json")
    body["captured_at"] = snapshot.captured_at.astimezone(UTC).isoformat()
    payload = json.dumps(
        body, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()
    record = put_record(
        store,
        article,
        article.version_id,
        article.version_num + 1,
        "html",
        payload,
        "application/json",
        snapshot=True,
    )
    insert_record(db, record)
    return record
