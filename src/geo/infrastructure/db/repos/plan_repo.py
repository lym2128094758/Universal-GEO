"""Project-scoped WP11 append-only plan, review and audit operations."""

import json
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection

from geo.infrastructure.db.repos.decision_repo import get_run, get_ticket


def lock(db: Connection, key: str) -> None:
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key,0))"), {"key": key}
    )


def scope(
    db: Connection, *, tenant: UUID, project: UUID, run: UUID, writing: bool
) -> dict:
    from geo.application.content_errors import ContentError, forbidden

    ticket = get_ticket(db, tenant, run)
    if ticket["project_id"] != project:
        raise forbidden()
    if ticket["status"] != "DECIDED":
        raise ContentError(
            409, "ERR_DECISION_NOT_READY", "Decision result is unavailable."
        )
    if writing:
        lock(db, f"geo.wp04.articles:{tenant}")
        lock(db, f"geo.wp11.plan:{run}")
    db.execute(
        text("SELECT set_config('geo.wp11_project_id', :project, true)"),
        {"project": str(project)},
    )
    return get_run(db, tenant, run)


def latest(db: Connection, run: UUID) -> dict | None:
    row = (
        db.execute(
            text("""
            SELECT plan_id,plan_sha256,archive,revision,parent_plan_id,created_at
            FROM geo_core.optimization_plans
            WHERE run_id=:run ORDER BY revision DESC LIMIT 1
        """),
            {"run": run},
        )
        .mappings()
        .one_or_none()
    )
    return dict(row) if row else None


def history(db: Connection, run: UUID) -> list[dict]:
    return [
        dict(row)
        for row in db.execute(
            text("""
                SELECT plan_id,plan_sha256,revision,parent_plan_id,created_at
                FROM geo_core.optimization_plans WHERE run_id=:run ORDER BY revision
            """),
            {"run": run},
        ).mappings()
    ]


def reviews(db: Connection, run: UUID) -> list[dict]:
    return [
        dict(row)
        for row in db.execute(
            text("""
                SELECT review_id,plan_id,resulting_plan_id,action,actor_id,approval_identity,
                   reason,changed_fields,trace_id,decision_mechanism,exploration_prob,reviewed_at
                FROM geo_core.optimization_plan_reviews WHERE run_id=:run ORDER BY reviewed_at,review_id
            """),
            {"run": run},
        ).mappings()
    ]


def revision(db: Connection, run: UUID, plan: UUID) -> dict | None:
    row = (
        db.execute(
            text("""
            SELECT plan_id,plan_sha256,archive,revision,parent_plan_id,created_at
            FROM geo_core.optimization_plans WHERE run_id=:run AND plan_id=:plan
        """),
            {"run": run, "plan": plan},
        )
        .mappings()
        .one_or_none()
    )
    return dict(row) if row else None


def insert_plan(db: Connection, archive: dict, sha256: str) -> None:
    db.execute(
        text("""
            INSERT INTO geo_core.optimization_plans
                (plan_id,tenant_id,project_id,run_id,revision,parent_plan_id,plan_sha256,archive,created_at)
            VALUES (:id,:tenant,:project,:run,:revision,:parent,:sha,CAST(:archive AS jsonb),:created_at)
        """),
        {
            "id": UUID(archive["plan"]["plan_id"]),
            "tenant": UUID(archive["scope"]["tenant_id"]),
            "project": UUID(archive["scope"]["project_id"]),
            "run": UUID(archive["decision_id"]),
            "revision": archive["plan_revision"],
            "parent": UUID(archive["parent_plan_id"])
            if archive["parent_plan_id"]
            else None,
            "sha": sha256,
            "archive": json.dumps(archive, ensure_ascii=False, allow_nan=False),
            "created_at": archive["created_at"],
        },
    )


def record_review(db: Connection, report: dict, values: dict) -> UUID:
    return db.execute(
        text("""
            INSERT INTO geo_core.optimization_plan_reviews
                (tenant_id,project_id,run_id,plan_id,resulting_plan_id,action,actor_id,
                 approval_identity,reason,changed_fields,trace_id,decision_mechanism,exploration_prob)
            VALUES (:tenant,:project,:run,:plan,:result,:action,:actor,'PROJECT_PLAN_REVIEWER',
                    :reason,:fields,:trace,:mechanism,NULL)
            RETURNING review_id,reviewed_at
        """),
        {
            "tenant": UUID(report["tenant_id"]),
            "project": UUID(report["project_id"]),
            "run": UUID(report["decision_id"]),
            "trace": UUID(report["trace_id"]),
            **values,
        },
    ).scalar_one()


def audit(
    db: Connection, report: dict, actor: str, event: str, plan: UUID, detail: dict
) -> None:
    db.execute(
        text("""
            INSERT INTO geo_core.audit_logs(trace_id,tenant_id,actor_id,action_type,target_entity,detail_jsonb)
            VALUES (:trace,:tenant,:actor,:event,:plan,CAST(:detail AS jsonb))
        """),
        {
            "trace": UUID(report["trace_id"]),
            "tenant": UUID(report["tenant_id"]),
            "actor": actor,
            "event": event,
            "plan": str(plan),
            "detail": json.dumps(detail, ensure_ascii=False, allow_nan=False),
        },
    )
