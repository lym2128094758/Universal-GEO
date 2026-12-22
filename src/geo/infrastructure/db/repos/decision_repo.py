"""Tenant-scoped Scheme Zero sources and append-only decision ledger."""

import json
from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection

from geo.application.content_errors import ContentError, forbidden
from geo.features.manifest import manifest


def enqueue(
    db: Connection, tenant: UUID, run: UUID, trace: UUID, source_article: UUID, request
) -> None:
    db.execute(
        text("""
        INSERT INTO geo_core.optimization_decision_requests(run_id,trace_id,tenant_id,project_id,
            source_article_id,article_version_id,request_jsonb)
        VALUES (:id,:trace,:tenant,:project,:article,:version,CAST(:request AS jsonb))
    """),
        {
            "id": run,
            "trace": trace,
            "tenant": tenant,
            "project": request.project_id,
            "article": source_article,
            "version": request.article_version_id,
            "request": request.model_dump_json(),
        },
    )


def get_ticket(db: Connection, tenant: UUID, run: UUID, *, lock: bool = False) -> dict:
    query = """SELECT run_id,trace_id,project_id,article_version_id,status,error_code,request_jsonb
        FROM geo_core.optimization_decision_requests WHERE tenant_id=:tenant AND run_id=:id"""
    suffix = " FOR UPDATE" if lock else ""
    row = (
        db.execute(text(query + suffix), {"tenant": tenant, "id": run})
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise forbidden()
    return dict(row)


def settle_ticket(
    db: Connection, run: UUID, status: str, reason: str | None = None
) -> None:
    db.execute(
        text("""
        UPDATE geo_core.optimization_decision_requests SET status=:status,error_code=:reason
        WHERE run_id=:id AND status='QUEUED'
    """),
        {"status": status, "reason": reason, "id": run},
    )


def load_snapshot(
    db: Connection,
    tenant: UUID,
    snapshot: UUID,
    version: UUID,
    at: datetime,
    *,
    research: bool,
) -> tuple[dict, dict]:
    config = manifest()
    args = {
        "tenant": tenant,
        "id": snapshot,
        "version": version,
        "at": at,
        "manifest": config["manifest_version"],
        "digest": config["content_sha256"],
        "research": research,
    }
    diagnosis = db.execute(
        text("""
        SELECT snapshot_jsonb FROM geo_core.article_diagnoses
        WHERE tenant_id=:tenant AND diagnosis_id=:id AND article_version_id=:version
          AND diagnosis_status='completed' AND decided_at<=:at AND diagnosed_at<=:at
          AND manifest_version=:manifest AND manifest_sha256=:digest
    """),
        args,
    ).scalar_one_or_none()
    if diagnosis is None:
        raise ContentError(
            409,
            "ERR_FEATURE_SNAPSHOT_UNAVAILABLE",
            "No available feature snapshot for this version.",
        )
    rows = (
        db.execute(
            text("""
        SELECT fv.feature_id,fv.feature_version,fv.value_jsonb,fv.availability,
               fv.scope_key,fv.scope,fv.provenance,fv.available_at,fv.computed_at,fv.as_of_ts
        FROM geo_core.feature_values fv JOIN geo_core.feature_registry fr USING (feature_id)
        WHERE fv.tenant_id=:tenant AND fv.diagnosis_id=:id
          AND fv.article_version_id=:version AND fv.manifest_version=:manifest AND fr.manifest_version=:manifest
          AND fr.status='ACTIVE' AND fr.manifest_sha256=:digest AND fr.created_at<=:at
          AND fv.as_of_ts<=:at AND fv.available_at<=:at AND fv.computed_at<=:at
          AND (fv.provenance->>'mode'='PRODUCTION'
             OR (:research AND fv.provenance->>'mode'='DIAGNOSTIC'))
          AND fv.provenance->>'method'<>'mock'
        ORDER BY fv.feature_id,fv.as_of_ts DESC,fv.computed_at DESC
    """),
            args,
        )
        .mappings()
        .all()
    )
    grouped = {}
    for row in rows:
        grouped.setdefault(row["feature_id"], []).append(dict(row))
    return diagnosis, grouped


def experiment_grant(
    db: Connection, tenant: UUID, request, at: datetime
) -> dict | None:
    row = (
        db.execute(
            text("""
        SELECT g.arm,g.allowed_strategies,g.approved_at,x.preregistration_hash
        FROM geo_core.decision_experiment_grants g
        JOIN geo_core.controlled_experiments x ON x.experiment_id=g.experiment_id AND x.tenant_id=g.tenant_id
        WHERE g.tenant_id=:tenant AND g.project_id=:project AND g.article_version_id=:version
        AND g.experiment_id=:experiment AND g.experiment_version=:ev AND g.platform_id=:platform
        AND g.surface_type::text=:surface AND g.approved_at<=:at AND g.expires_at>:at
        AND x.created_at<=:at AND x.attribution_status='RUNNING' AND x.preregistration_hash IS NOT NULL
        AND x.prereg_config_jsonb->>'evidence_origin'='project'
        AND x.prereg_config_jsonb->>'experiment_version'=:ev
    """),
            {
                "tenant": tenant,
                "project": request.project_id,
                "version": request.article_version_id,
                "experiment": request.experiment_id,
                "ev": request.experiment_version,
                "platform": request.platform_id,
                "surface": request.surface_type,
                "at": at,
            },
        )
        .mappings()
        .one_or_none()
    )
    return dict(row) if row is not None else None


def history_at(
    db: Connection,
    tenant: UUID,
    platform: str,
    surface: str,
    industry: str | None,
    at: datetime,
) -> tuple[list[str], list[str]]:
    if industry is None:
        return [], []
    args = {
        "tenant": tenant,
        "platform": platform,
        "surface": surface,
        "industry": industry,
        "at": at,
    }
    tombstones = (
        db.execute(
            text("""
        SELECT DISTINCT strategy_id FROM geo_core.failure_cases
        WHERE tenant_id=:tenant AND is_negative_tombstone AND strategy_id IS NOT NULL AND created_at<=:at
        AND root_cause_jsonb->>'platform_id'=:platform AND root_cause_jsonb->>'surface_type'=:surface
        AND root_cause_jsonb->>'industry_id'=:industry ORDER BY strategy_id
    """),
            args,
        )
        .scalars()
        .all()
    )
    cases = (
        db.execute(
            text("""
        SELECT case_id FROM geo_core.case_library
        WHERE tenant_id=:tenant AND anonymization_verified AND created_at<=:at
        AND structured_diff_jsonb->>'platform_id'=:platform AND structured_diff_jsonb->>'surface_type'=:surface
        AND structured_diff_jsonb->>'industry_id'=:industry
        AND structured_diff_jsonb->>'observation_status'='SETTLED'
        AND structured_diff_jsonb->>'consent_active'='true'
        AND CASE WHEN pg_input_is_valid(structured_diff_jsonb->>'available_at_utc','timestamp with time zone')
                 AND structured_diff_jsonb->>'available_at_utc' ~ '(Z|[+]00:00)$'
                 THEN (structured_diff_jsonb->>'available_at_utc')::timestamptz<=:at ELSE FALSE END
        ORDER BY created_at DESC,case_id LIMIT 3
    """),
            args,
        )
        .scalars()
        .all()
    )
    return list(tombstones), list(map(str, cases))


def persist(db: Connection, report: dict) -> None:
    refs = {
        "id": report["decision_id"],
        "trace": report["trace_id"],
        "tenant": report["tenant_id"],
        "article": report["source_article_id"],
        "version": report["article_version_id"],
        "project": report["project_id"],
        "experiment": report["experiment_id"],
        "diagnosis": report["feature_snapshot_id"],
        "action": report["action"],
        "at": report["decision_timestamp"],
        "snapshot": json.dumps(report, ensure_ascii=False, allow_nan=False),
        "candidates": json.dumps(report["candidate_strategy_pool"]),
        "selected": json.dumps(
            {"selected_strategy_ids": report["selected_strategies"]}
        ),
        "not_selected": [
            item["strategy_id"] for item in report["unselected_strategies"]
        ],
        "facts": report["authorized_fact_ids"],
    }
    db.execute(
        text("""
        INSERT INTO geo_core.generation_runs(
          run_id,trace_id,tenant_id,source_article_id,experiment_id,decision_action,decision_mechanism,
          exploration_prob,candidate_set_jsonb,selected_plan_jsonb,unselected_strategies,authorized_fact_ids,
          llm_model_snapshot_id,prompt_template_ver,decided_at,wp10_project_id,wp10_article_version_id,
          wp10_feature_snapshot_id,wp10_snapshot)
        VALUES (:id,:trace,:tenant,:article,:experiment,:action,'deterministic_rule',NULL,CAST(:candidates AS jsonb),
          CAST(:selected AS jsonb),:not_selected,CAST(:facts AS uuid[]),'NOT_EXECUTED','NOT_EXECUTED',:at,
          :project,:version,:diagnosis,CAST(:snapshot AS jsonb))
    """),
        refs,
    )
    db.execute(
        text("""
        INSERT INTO geo_core.audit_logs(trace_id,tenant_id,actor_id,action_type,target_entity,detail_jsonb)
        VALUES (:trace,:tenant,CAST(CAST(:tenant AS uuid) AS text),'WP10_DECISION',:id,
          jsonb_build_object('reason',CAST(:reason AS text),'solver_status',CAST(:solver_status AS text)))
    """),
        refs | {"reason": report["reason"], "solver_status": report["solver_status"]},
    )
    if report["failure_codes"]:
        db.execute(
            text("""
            INSERT INTO geo_core.failure_cases(tenant_id,run_id,experiment_id,failure_taxonomy,root_cause_jsonb)
            VALUES (:tenant,:id,:experiment,:code,jsonb_build_object('trace_id',CAST(:trace AS text)))
        """),
            [refs | {"code": code} for code in report["failure_codes"]],
        )


def get_run(db: Connection, tenant: UUID, run_id: UUID) -> dict:
    value = db.scalar(
        text("""
        SELECT wp10_snapshot FROM geo_core.generation_runs
        WHERE tenant_id=:tenant AND run_id=:id AND wp10_snapshot IS NOT NULL
    """),
        {"tenant": tenant, "id": run_id},
    )
    if value is None:
        raise forbidden()
    return value
