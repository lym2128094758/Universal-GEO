"""Persistence and immutable WP11–WP13 receipt lookup in an authorized project transaction."""

from hashlib import sha256
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection

from geo.decision.shadow_models import ArticleState, Result, Verification


def _check_graph(result: Result) -> ArticleState:
    states = {s.fingerprint: s for s in result.history}
    root = states.get(result.initial)
    if (
        not root
        or len(states) != len(result.history)
        or result.best not in states
        or root.parent
    ):
        raise ValueError("INVALID_REPLAY_GRAPH")
    seen = {result.initial}
    for node in result.history:
        if node.fingerprint == result.initial:
            continue
        if (
            node.tenant_id,
            node.project_id,
            node.original_version,
            node.original_sha256,
            node.as_of,
        ) != (
            root.tenant_id,
            root.project_id,
            root.original_version,
            root.original_sha256,
            root.as_of,
        ) or node.parent not in seen:
            raise ValueError("INVALID_REPLAY_PARENT")
        parent = states[node.parent]
        if (
            node.applied[:-1] != parent.applied
            or node.remaining.steps != parent.remaining.steps - 1
            or node.previous_digests
            != (*parent.previous_digests, parent.content_digest)
            or any(
                getattr(node.remaining, key) > getattr(parent.remaining, key)
                for key in ("edits", "added", "cost")
            )
        ):
            raise ValueError("INVALID_REPLAY_TRANSITION")
        seen.add(node.fingerprint)
    if states[result.best].applied[len(root.applied) :] != result.action_path:
        raise ValueError("INVALID_REPLAY_WINNER")
    return root


def _payload(result: Result) -> tuple[str, str]:
    value = result.model_dump_json()
    return value, sha256(value.encode()).hexdigest()


def store(db: Connection, request_id: UUID, result: Result) -> Result:
    root = _check_graph(result)
    payload, digest = _payload(result)
    args = {
        "tenant": root.tenant_id,
        "project": root.project_id,
        "request": request_id,
        "version": root.original_version,
        "initial": result.initial,
        "digest": digest,
        "payload": payload,
        "schema": root.schema_version,
        "source_sha": root.original_sha256,
    }
    # INSERT ... SELECT ties the immutable root snapshot to the project's actual original.
    db.execute(
        text("""
        INSERT INTO geo_core.shadow_planning_runs
          (tenant_id, project_id, request_id, source_article_id, original_version_id,
           initial_hash, result_hash, schema_version, result)
        SELECT :tenant, :project, :request, a.source_article_id, v.version_id, :initial,
               :digest, :schema, CAST(:payload AS jsonb)
        FROM geo_core.article_versions AS v
        JOIN geo_core.source_articles AS a USING (tenant_id, source_article_id)
        WHERE v.tenant_id=:tenant AND a.portfolio_id=:project
          AND v.version_id=:version AND v.origin_type='human_original'
          AND a.content_sha256=:source_sha
        ON CONFLICT (tenant_id,project_id,request_id) DO NOTHING
    """),
        args,
    )
    stored = replay(db, root.tenant_id, root.project_id, request_id)
    if stored is None:
        raise LookupError("ORIGINAL_OR_PROJECT_UNAVAILABLE")
    if _payload(stored)[1] != digest:
        raise ValueError("SHADOW_REQUEST_CONFLICT")
    return stored


def replay(
    db: Connection, tenant: UUID, project: UUID, request_id: UUID
) -> Result | None:
    row = (
        db.execute(
            text("""
        SELECT initial_hash,result_hash,result FROM geo_core.shadow_planning_runs
        WHERE tenant_id=:tenant AND project_id=:project AND request_id=:request
    """),
            {"tenant": tenant, "project": project, "request": request_id},
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        return None
    result = Result.model_validate(row["result"])
    root = _check_graph(result)
    if (
        _payload(result)[1] != row["result_hash"]
        or result.initial != row["initial_hash"]
        or (root.tenant_id, root.project_id) != (tenant, project)
    ):
        raise ValueError("SHADOW_HISTORY_INTEGRITY")
    return result


def checked_candidate(
    db: Connection, state: ArticleState, candidate: UUID
) -> tuple[dict, Verification] | None:
    """Return recorded evidence only. This receipt cannot grant new execution authority."""
    row = (
        db.execute(
            text("""
        SELECT g.receipt, g.generation_id, r.review_id, v.audit_id
        FROM geo_core.wp12_generation_attempts AS g
        JOIN geo_core.verification_audits AS v ON v.wp13_candidate_id=g.candidate_version_id
          AND v.tenant_id=g.tenant_id AND v.wp13_project_id=g.project_id
        JOIN geo_core.optimization_plan_reviews AS r ON r.plan_id=g.plan_id AND r.run_id=g.decision_id
          AND r.tenant_id=g.tenant_id AND r.project_id=g.project_id
        WHERE g.tenant_id=:tenant AND g.project_id=:project AND g.candidate_version_id=:candidate
          AND g.source_version_id=:version AND g.status='SUCCEEDED' AND r.action='APPROVE'
          AND g.receipt ->> 'review_id'=CAST(r.review_id AS text)
          AND g.created_at <= :cutoff AND v.audited_at <= :cutoff AND r.reviewed_at <= g.created_at
          AND v.wp13_mode='OFFLINE_RESEARCH'
          AND v.audit_detail_jsonb ->> 'deterministic_status'='PASS'
          AND NOT COALESCE((v.audit_detail_jsonb ->> 'publication_eligible')::boolean, false)
          AND g.receipt ->> 'source_sha256'=:sha
          AND NOT EXISTS (SELECT 1 FROM geo_core.verification_audits AS newer
                WHERE newer.tenant_id=v.tenant_id AND newer.wp13_project_id=v.wp13_project_id
                AND newer.wp13_candidate_id=v.wp13_candidate_id
                AND newer.audited_at<=:cutoff
                AND (newer.audited_at,newer.audit_id)>(v.audited_at,v.audit_id))
        ORDER BY v.audited_at DESC,r.reviewed_at DESC,v.audit_id,r.review_id LIMIT 1
    """),
            {
                "tenant": state.tenant_id,
                "project": state.project_id,
                "candidate": candidate,
                "version": state.current_version or state.original_version,
                "cutoff": state.as_of,
                "sha": state.content_digest,
            },
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        return None
    receipt = row["receipt"]
    return receipt, Verification(
        status="PASS",
        mode="ISOLATED_WP13",
        wp11_approval=str(row["review_id"]),
        wp12_receipt=str(row["generation_id"]),
        wp13_receipt=str(row["audit_id"]),
        candidate_version=candidate,
        verified_parent=state.content_digest,
        verified_digest=receipt["generated_sha256"],
        tenant_id=state.tenant_id,
        project_id=state.project_id,
    )
