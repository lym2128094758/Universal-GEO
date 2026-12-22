"""Store isolated, versioned candidates and append-only WP12 receipts."""

import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection

from geo.document_processing.retention import CONTENT_TYPES
from geo.generation.labeling import AI_STATUS
from geo.infrastructure.db.repos.retention_repo import insert_record, put_record
from geo.infrastructure.storage.object_store import ObjectKey, ObjectStore


def find_attempt(db: Connection, decision: UUID, plan: UUID, key: str):
    return (
        db.execute(
            text("""
        SELECT plan_id,plan_hash,status,receipt,request_key FROM geo_core.wp12_generation_attempts
        WHERE decision_id=:decision AND (request_key=:key OR
          (plan_id=:plan AND status IN ('SUCCEEDED','NO_OP','TECHNICAL_TICKET')))
        ORDER BY (request_key=:key) DESC LIMIT 1
    """),
            {"decision": decision, "plan": plan, "key": key},
        )
        .mappings()
        .one_or_none()
    )


def store_candidate(
    db: Connection,
    store: ObjectStore,
    article,
    version: UUID,
    result: bytes,
    input_format: str,
    generation: UUID,
    plan: UUID,
) -> str:
    number = db.scalar(
        text("""
        SELECT COALESCE(max(version_num),-1)+1 FROM geo_core.article_versions
        WHERE source_article_id=:source AND tenant_id=:tenant
    """),
        {"source": article.source_article_id, "tenant": article.tenant_id},
    )
    key = ObjectKey(article.tenant_id, article.root_family_id, f"{version}-raw")
    already_present = store.exists(key)
    try:
        record = put_record(
            store,
            article,
            version,
            number + 1,
            input_format,
            result,
            CONTENT_TYPES[input_format],
        )
        db.execute(
            text("""
            INSERT INTO geo_core.article_versions (
              version_id,tenant_id,source_article_id,parent_version_id,version_num,
              origin_type,content_markdown,structured_meta,ai_label_status
            ) VALUES (:version,:tenant,:source,:parent,:number,'system_generated',
              :content,CAST(:meta AS jsonb),:label)
        """),
            {
                "version": version,
                "tenant": article.tenant_id,
                "source": article.source_article_id,
                "parent": article.version_id,
                "number": number,
                "content": result.decode(),
                "meta": json.dumps(
                    {
                        "wp12_isolated": True,
                        "verification_status": "PENDING_WP13",
                        "input_format": input_format,
                        "title": article.title,
                        "content_sha256": record.content_sha256,
                        "raw_body_uri": record.raw_object_uri,
                        "raw_html_uri": record.raw_object_uri,
                        "generation_id": str(generation),
                        "plan_id": str(plan),
                    }
                ),
                "label": AI_STATUS,
            },
        )
        insert_record(db, record)
    except Exception:
        if not already_present and store.exists(key):
            store.delete(key)
        raise
    return record.raw_object_uri


def save_attempt(
    db: Connection, report: dict, result: dict, key: str, actor: str
) -> None:
    db.execute(
        text("""
        INSERT INTO geo_core.wp12_generation_attempts(
          generation_id,tenant_id,project_id,decision_id,plan_id,plan_hash,source_article_id,
          source_version_id,candidate_version_id,request_key,status,receipt
        ) VALUES (
          :id,:tenant,:project,:decision,:plan,:hash,:source,:version,:candidate,:key,:status,CAST(:receipt AS jsonb)
        )
    """),
        {
            "id": UUID(result["run_id"]),
            "tenant": UUID(report["tenant_id"]),
            "project": UUID(report["project_id"]),
            "decision": UUID(report["decision_id"]),
            "plan": UUID(result["plan_id"]),
            "hash": result["plan_hash"],
            "source": UUID(report["source_article_id"]),
            "version": UUID(report["article_version_id"]),
            "candidate": UUID(result["candidate_version_id"])
            if result["candidate_version_id"]
            else None,
            "key": key,
            "status": result["status"],
            "receipt": json.dumps(result, ensure_ascii=False, allow_nan=False),
        },
    )
    from geo.infrastructure.db.repos.plan_repo import audit

    audit(
        db,
        report,
        actor,
        "WP12_GENERATION",
        UUID(result["plan_id"]),
        {
            "generation_id": result["run_id"],
            "status": result["status"],
            "candidate_version_id": result["candidate_version_id"],
            "failure_reason": result.get("failure_reason"),
        },
    )


def candidate_receipt(db: Connection, candidate: UUID) -> dict | None:
    return db.scalar(
        text("""
        SELECT receipt FROM geo_core.wp12_generation_attempts
        WHERE candidate_version_id=:candidate AND status='SUCCEEDED'
    """),
        {"candidate": candidate},
    )
