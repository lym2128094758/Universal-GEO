"""Exact-scope feature storage and decision-time reads."""

import json
from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection, RowMapping

from geo.features.manifest import manifest
from geo.features.pit import dynamic_evidence, visible_at
from geo.features.scope import Computation, FeatureScope


def _identity(scope: FeatureScope, computation: Computation) -> str:
    return json.dumps(
        scope.model_dump(mode="json", exclude_none=True)
        | {"computation": computation.model_dump(mode="json", exclude_none=True)},
        sort_keys=True,
    )


def write_scoped_feature(
    db: Connection,
    diagnosis_id: UUID,
    feature_id: str,
    entry: dict,
    scope: FeatureScope,
    computation: Computation,
    *,
    available_at: datetime,
) -> None:
    config = manifest()
    if feature_id not in {item["feature_id"] for item in config["features"]}:
        raise ValueError("Unknown frozen feature.")
    if feature_id == "F_EV_DIR" and scope.kind != "STRATEGY_CONTEXT":
        raise ValueError("Dynamic evidence requires a scoped strategy version.")
    if feature_id.startswith("F_QRY_") and scope.kind not in {
        "QUERY",
        "QUERY_PLATFORM",
    }:
        raise ValueError("Query features require a versioned query.")
    if computation.method == "neural" and not scope.model_snapshot_id:
        raise ValueError("Neural features require a frozen model snapshot.")
    if (
        computation.method == "neural"
        and feature_id in {"F_ART_01", "F_QRY_01"}
        and not scope.embedding_space_id
    ):
        raise ValueError("Vector features require an embedding space.")
    if computation.mode == "PRODUCTION" and entry.get("approximate"):
        raise ValueError("Approximate features cannot enter the production reader.")
    if computation.mode == "PRODUCTION" and not db.scalar(
        text("""
            SELECT EXISTS (SELECT 1 FROM geo_core.feature_registry
              WHERE feature_id=:feature AND manifest_version=:manifest
                AND manifest_sha256=:digest AND status='ACTIVE')
        """),
        {
            "feature": feature_id,
            "manifest": config["manifest_version"],
            "digest": config["content_sha256"],
        },
    ):
        raise ValueError("The feature is not enabled for production writes.")

    diagnosis = (
        db.execute(
            text("""
        SELECT d.*,a.root_family_id
        FROM geo_core.article_diagnoses d
        JOIN geo_core.source_articles a USING (tenant_id,source_article_id)
        WHERE d.diagnosis_id=:id AND a.portfolio_id=:project AND d.diagnosis_status='completed'
          AND d.manifest_version=:manifest AND d.manifest_sha256=:digest
    """),
            {
                "id": diagnosis_id,
                "project": scope.project_id,
                "manifest": config["manifest_version"],
                "digest": config["content_sha256"],
            },
        )
        .mappings()
        .one()
    )
    if not visible_at(available_at, diagnosis["decided_at"]):
        raise ValueError("Feature inputs were unavailable at the decision time.")
    value = entry["value"]
    if feature_id == "F_EV_DIR" and entry["status"] == "AVAILABLE":
        value = dynamic_evidence(value, available_at, diagnosis["decided_at"])
        entry = entry | {"value": value}
    if entry["status"] != "AVAILABLE" and value is not None:
        raise ValueError("Missing features require a null value.")
    db.execute(
        text("""
        INSERT INTO geo_core.feature_values(
          feature_id,source_article_id,root_family_id,feature_version,numeric_value,as_of_ts,
          computed_at,tenant_id,diagnosis_id,value_jsonb,availability,scope,article_version_id,
          manifest_version,available_at,provenance)
        VALUES (:feature,:article,:family,:version,:number,:asof,
          clock_timestamp(),:tenant,:diagnosis,CAST(:entry AS jsonb),:state,CAST(:scope AS jsonb),:article_version,
          :manifest,:available,CAST(:provenance AS jsonb))
    """),
        {
            "feature": feature_id,
            "article": diagnosis["source_article_id"],
            "family": diagnosis["root_family_id"],
            "version": entry["extractor_version"],
            "number": value if isinstance(value, int | float) else None,
            "asof": diagnosis["decided_at"],
            "tenant": diagnosis["tenant_id"],
            "diagnosis": diagnosis_id,
            "entry": json.dumps(entry, allow_nan=False),
            "state": entry["status"],
            "scope": _identity(scope, computation),
            "article_version": diagnosis["article_version_id"],
            "manifest": config["manifest_version"],
            "available": available_at,
            "provenance": computation.model_dump_json(),
        },
    )


def read_scoped_feature(
    db: Connection,
    *,
    tenant_id: UUID,
    article_version_id: UUID,
    feature_id: str,
    feature_version: str,
    scope: FeatureScope,
    computation: Computation,
    decided_at: datetime,
    research: bool = False,
) -> RowMapping | None:
    if decided_at.utcoffset() is None:
        raise ValueError("Decision time requires a timezone.")
    if not research and computation.mode != "PRODUCTION":
        return None
    config = manifest()
    return (
        db.execute(
            text("""
        SELECT fv.*
        FROM geo_core.feature_values fv
        JOIN geo_core.feature_registry fr USING (feature_id,manifest_version)
        JOIN geo_core.article_diagnoses d ON d.diagnosis_id=fv.diagnosis_id
          AND d.tenant_id=fv.tenant_id AND d.article_version_id=fv.article_version_id
        WHERE fv.tenant_id=:tenant AND fv.article_version_id=:article_version
          AND fv.feature_id=:feature AND fv.feature_version=:feature_version
          AND fv.manifest_version=:manifest AND fr.manifest_sha256=:digest AND d.manifest_sha256=:digest
          AND fr.created_at <= :at AND (fr.status='ACTIVE' OR :research)
          AND fv.scope_key=CAST(CAST(:scope AS jsonb) AS text)
          AND fv.as_of_ts <= :at AND fv.available_at <= :at AND fv.computed_at <= :at
          AND (fv.provenance->>'mode'='PRODUCTION' OR :research)
          AND NOT EXISTS (
            SELECT 1 FROM geo_core.restricted_material_versions rv
            WHERE rv.version_id=fv.article_version_id
               OR EXISTS (
                 SELECT 1 FROM jsonb_array_elements(COALESCE(fv.value_jsonb->'references','[]')) ref
                 WHERE ref->>'article_version_id'=rv.version_id::text
               )
          )
        ORDER BY fv.as_of_ts DESC, fv.computed_at DESC, fv.feature_val_id DESC
        LIMIT 1
    """),
            {
                "tenant": tenant_id,
                "article_version": article_version_id,
                "feature": feature_id,
                "feature_version": feature_version,
                "manifest": config["manifest_version"],
                "digest": config["content_sha256"],
                "scope": _identity(scope, computation),
                "at": decided_at,
                "research": research,
            },
        )
        .mappings()
        .one_or_none()
    )
