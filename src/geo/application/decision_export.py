"""Content-free PIT projection of the authoritative optimization ledger."""

import json
from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection

from geo.application.content_errors import ContentError
from geo.decision.scheme_zero import authorize_replay, replay
from geo.infrastructure.db.repos import plan_repo

IDENTITY = (
    "tenant_id",
    "project_id",
    "decision_id",
    "trace_id",
    "root_family_id",
    "article_version_id",
    "feature_snapshot_id",
    "feature_version",
    "platform_id",
    "surface_type",
    "query_id",
    "query_intent_type",
    "decision_timestamp",
    "as_of_ts",
    "strategy_version",
    "operation_profile",
    "mode",
    "decision_mechanism",
    "exploration_prob",
    "experiment_id",
    "experiment_version",
    "experiment_arm",
    "action",
    "reason",
    "selected_strategies",
    "solver_inputs",
    "constraint_snapshot",
    "budget_snapshot",
    "blocking_reasons",
)
CANDIDATE = (
    "strategy_id",
    "strategy_version",
    "lifecycle",
    "required",
    "excluded",
    "candidate_eligible",
    "planning_eligible",
    "execution_eligible",
    "publication_eligible",
    "rejection_reasons",
    "missing_fact_types",
    "authorized_fact_ids",
    "target_block_ids",
    "operations",
    "score",
)


def fields(value: dict, names: tuple[str, ...]) -> dict:
    return {key: value[key] for key in names if key in value}


def rows(db: Connection, sql: str, scope: dict) -> list[dict]:
    return [dict(row) for row in db.execute(text(sql), scope).mappings()]


def export_decision(
    db: Connection,
    tenant: UUID,
    project: UUID,
    run: UUID,
    cutoff: datetime,
) -> str:
    report = plan_repo.scope(db, tenant=tenant, project=project, run=run, writing=False)
    authorize_replay(db, tenant, report)
    if (
        cutoff.tzinfo is None
        or cutoff > db.scalar(text("SELECT clock_timestamp()"))
        or cutoff < datetime.fromisoformat(report["decision_timestamp"])
    ):
        raise ContentError(
            409, "ERR_EXPORT_CUTOFF", "Cutoff must cover a retained decision."
        )
    scope = {"tenant": tenant, "project": project, "run": run, "cutoff": cutoff}
    plans = rows(
        db,
        """
        SELECT plan_id,plan_sha256,revision,created_at, archive->>'disposition' AS disposition
        FROM geo_core.optimization_plans
        WHERE tenant_id=:tenant AND project_id=:project AND run_id=:run AND created_at<=:cutoff
        ORDER BY revision
    """,
        scope,
    )
    reviews = [
        fields(
            review,
            (
                "plan_id",
                "review_id",
                "action",
                "resulting_plan_id",
                "decision_mechanism",
                "exploration_prob",
                "reviewed_at",
            ),
        )
        for review in plan_repo.reviews(db, run)
        if review["reviewed_at"] <= cutoff
    ]
    attempts = rows(
        db,
        """
        SELECT generation_id,plan_id,candidate_version_id,status,created_at,
               receipt->>'failure_reason' AS failure_reason,
               receipt->>'is_mock' AS is_mock,
               receipt->'result' AS metadata,receipt->'patches' AS patches
        FROM geo_core.wp12_generation_attempts
        WHERE tenant_id=:tenant AND project_id=:project AND decision_id=:run AND created_at<=:cutoff
        ORDER BY created_at,generation_id
    """,
        scope,
    )
    for attempt in attempts:
        attempt["metadata"] = fields(
            attempt["metadata"] or {},
            (
                "provider_name",
                "model_snapshot_id",
                "prompt_version",
                "token_in",
                "token_out",
                "api_cost_cny",
                "latency_ms",
            ),
        )
        attempt["patches"] = [
            fields(
                p,
                (
                    "operation_id",
                    "operation_version",
                    "block_id",
                    "action",
                    "original_byte_start",
                    "original_byte_end",
                    "amount",
                ),
            )
            for p in (attempt["patches"] or ())
        ]
    verification = rows(
        db,
        """
        SELECT audit_id, audited_at, fact_gate_passed, cascade_conflicts_cnt,
               audit_detail_jsonb->>'deterministic_status' AS deterministic_status
        FROM geo_core.verification_audits
        WHERE tenant_id=:tenant AND run_id=:run AND audited_at<=:cutoff
        ORDER BY audited_at,audit_id
    """,
        scope,
    )

    output = fields(report, IDENTITY) | {
        "schema_version": "infra-decision-export-1",
        "cutoff": cutoff,
        "source_sha256": next(
            (s.get("source_sha256") for s in report["stages"] if s["step"] == 2), None
        ),
        "freeze_ratio": next(
            (s.get("freeze_ratio") for s in report["stages"] if s["step"] == 2), None
        ),
        "query_intent_source": report["context_supply"]["query.intent_type"]["source"],
        "feature_statuses": {
            k: fields(v, ("status", "feature_version", "available_at"))
            for k, v in report["features"].items()
        },
        "solver": fields(
            report["solver"],
            (
                "status",
                "seed",
                "workers",
                "scale",
                "solver_version",
                "objective",
                "best_bound",
                "selected",
                "tie_break",
            ),
        ),
        "candidates": [
            fields(item, CANDIDATE)
            | {
                "conditions": [
                    fields(cond, ("field", "operator", "truth", "feature_version"))
                    for cond in item["conditions"]
                ]
            }
            for item in report["candidate_strategy_pool"]
        ],
        "replay_matches": replay(report)["matches"],
        "preregistration_hash": (report.get("experiment_approval") or {}).get(
            "preregistration_hash"
        ),
        "plans": plans,
        "reviews": reviews,
        "execution": attempts,
        "verification": verification,
        "outcome_maturity": "UNOBSERVED",
        "feedback_available_at": None,
    }
    return (
        json.dumps(
            output, ensure_ascii=False, sort_keys=True, default=str, allow_nan=False
        )
        + "\n"
    )
