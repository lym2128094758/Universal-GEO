"""Transaction-scoped storage for the offline experiment runner."""

import json
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection

from geo.experiments.assignment import assign
from geo.experiments.provenance import digest
from geo.experiments.registration import TRANSITIONS, Observation, Protocol, RunState
from geo.infrastructure.db.repos.plan_repo import lock
from geo.infrastructure.db.repos.strategy_repo import read_policy
from geo.strategies.lifecycle import freshness


@dataclass(frozen=True)
class RunScope:
    tenant_id: UUID
    project_id: UUID
    run_id: UUID


SCOPE = "tenant_id=:tenant_id AND project_id=:project_id AND run_id=:run_id"
KEYS = "tenant_id,project_id,run_id"
VALUES = ":tenant_id,:project_id,:run_id"


def current(db: Connection, scope: RunScope) -> tuple[Protocol, RunState, int]:
    data = (
        db.execute(
            text(f"""
        SELECT manifest,prereg_hash,state,sequence FROM geo_core.exp_runs
        JOIN geo_core.exp_events USING ({KEYS})
        WHERE {SCOPE} ORDER BY sequence DESC LIMIT 1
    """),
            asdict(scope),
        )
        .mappings()
        .one_or_none()
    )
    if data is None:
        raise ValueError("Run unavailable in this project.")
    protocol = Protocol.model_validate(data["manifest"])
    if protocol.preregistration_hash != data["prereg_hash"]:
        raise ValueError("Preregistration integrity check failed.")
    return protocol, RunState(data["state"]), data["sequence"]


def _event(db, scope, sequence, state, actor, reason):
    db.execute(
        text(f"""
        INSERT INTO geo_core.exp_events ({KEYS},sequence,state,actor,reason)
        VALUES ({VALUES},:sequence,:state,:actor,:reason)
    """),
        asdict(scope)
        | {"sequence": sequence, "state": state, "actor": actor, "reason": reason},
    )


def _assert_version(
    db: Connection, scope: RunScope, family: UUID, version: UUID
) -> None:
    row = db.execute(
        text("""
        SELECT EXISTS (SELECT 1 FROM geo_core.restricted_material_versions x WHERE x.version_id=v.version_id)
        FROM geo_core.article_versions v
        JOIN geo_core.source_articles a USING (tenant_id,source_article_id)
        JOIN geo_core.retained_article_objects r ON r.article_version_id=v.version_id AND r.object_kind='raw'
        WHERE v.tenant_id=:tenant AND a.portfolio_id=:project
          AND a.root_family_id=:family AND v.version_id=:version
    """),
        {
            "tenant": scope.tenant_id,
            "project": scope.project_id,
            "family": family,
            "version": version,
        },
    ).one_or_none()
    if row is None or row[0]:
        raise ValueError("Article version is absent, outside scope, or restricted.")


def _guard_strategy(db: Connection, scope: RunScope, protocol: Protocol):
    now: datetime = db.scalar(text("SELECT statement_timestamp()"))
    # This is an isolated eligibility check only, with production authority unchanged.
    for strategy, version in protocol.strategy_versions.items():
        row = db.execute(
            text("""
            SELECT strategy_version,lifecycle_status FROM geo_core.geo_strategies
            WHERE strategy_id=:strategy ORDER BY version_num DESC LIMIT 1
        """),
            {"strategy": strategy},
        ).one_or_none()
        if (
            not row
            or row.strategy_version != version
            or not row.lifecycle_status.startswith("S2_")
        ):
            raise ValueError("Strategy version is unavailable for the isolated run.")
        policy = read_policy(
            db, scope.tenant_id, strategy, version, protocol.platform, now
        )
        if policy and freshness(policy, now, protocol.model_version):
            raise ValueError("Strategy authorization is not current.")


def register(db: Connection, scope: RunScope, protocol: Protocol) -> None:
    lock(db, f"geo.exp.run:{scope}")
    created = db.execute(
        text(f"""
        INSERT INTO geo_core.exp_runs ({KEYS},experiment_id,revision,environment,source,prereg_hash,manifest)
        VALUES ({VALUES},:experiment_id,:revision,:environment,:source,:hash,CAST(:manifest AS jsonb))
        ON CONFLICT ({KEYS}) DO NOTHING RETURNING created_at
    """),
        asdict(scope)
        | protocol.model_dump(exclude={"arms"})
        | {
            "hash": protocol.preregistration_hash,
            "manifest": protocol.model_dump_json(),
        },
    ).scalar_one_or_none()
    if created is None:
        existing, _, _ = current(db, scope)
        if existing.preregistration_hash != protocol.preregistration_hash:
            raise ValueError("Run ID was already bound to a different manifest.")
        return
    for family, versions in protocol.versions.items():
        for version in set(versions.values()):
            _assert_version(db, scope, family, version)
    assignments = assign(
        protocol.experiment_id,
        protocol.families,
        protocol.arms,
        mode=protocol.allocation,
        seed=protocol.seed,
        assigned_at=created,
    )
    for assignment in assignments:
        db.execute(
            text(f"""
            INSERT INTO geo_core.exp_assignments ({KEYS},assignment_id,family_id,article_version_id,
                arm_id,assigned_at,hold_reason,decision_mechanism,exploration_prob)
            VALUES ({VALUES},:assignment_id,:family_id,:article_version_id,:arm_id,
                :assigned_at,:hold_reason,:decision_mechanism,:exploration_prob)
        """),
            asdict(scope)
            | assignment.model_dump()
            | {
                "article_version_id": protocol.versions[assignment.family_id].get(
                    assignment.arm_id
                ),
            },
        )
    _event(db, scope, 1, RunState.DRAFT, protocol.creator, "CREATE_ISOLATED_RUN")


def transition(
    db: Connection,
    scope: RunScope,
    target: RunState,
    *,
    actor: str,
    reason: str,
) -> None:
    lock(db, f"geo.exp.run:{scope}")
    protocol, state, sequence = current(db, scope)
    if target not in TRANSITIONS.get(state, set()):
        raise ValueError("Invalid experiment transition.")
    if target == RunState.APPROVED and actor.strip() == protocol.creator.strip():
        raise ValueError("Run approval requires an independent reviewer.")
    if target == RunState.RUNNING:
        _guard_strategy(db, scope, protocol)
    _event(db, scope, sequence + 1, target, actor, reason)


def record(
    db: Connection,
    scope: RunScope,
    observation: Observation,
    *,
    request_id: UUID,
    attempt: int,
) -> None:
    lock(db, f"geo.exp.run:{scope}")
    protocol, state, _ = current(db, scope)
    if state != RunState.RUNNING:
        raise ValueError("Run is unavailable for collection.")
    if (
        observation.query_id not in protocol.query_versions
        or observation.repeat_index >= protocol.repeats
    ):
        raise ValueError("Observation exceeds the registered query or repeat plan.")
    _guard_strategy(db, scope, protocol)
    assigned = db.execute(
        text(f"""
        SELECT family_id, article_version_id FROM geo_core.exp_assignments
        WHERE {SCOPE} AND assignment_id=:assignment
    """),
        asdict(scope) | {"assignment": observation.assignment_id},
    ).one_or_none()
    if (
        assigned is None
        or assigned.article_version_id != observation.article_version_id
    ):
        raise ValueError("Observation does not bind the assignment version.")
    if (
        protocol.query_families
        and protocol.query_families[observation.query_id] != assigned.family_id
    ):
        raise ValueError("Query does not belong to the assigned family.")
    _assert_version(db, scope, assigned.family_id, observation.article_version_id)
    now = db.scalar(text("SELECT statement_timestamp()"))
    if not protocol.window_start <= now < protocol.window_end:
        raise ValueError("Observation is outside its preregistered window.")
    params = (
        asdict(scope)
        | observation.model_dump()
        | {
            "request": request_id,
            "payload": observation.model_dump_json(),
        }
    )
    db.execute(
        text(f"""
        INSERT INTO geo_core.exp_observations ({KEYS},assignment_id,article_version_id,
            query_id,repeat_index,payload,request_id)
        VALUES ({VALUES},:assignment_id,:article_version_id,:query_id,:repeat_index,
            CAST(:payload AS jsonb),:request)
        ON CONFLICT ({KEYS},assignment_id,query_id,repeat_index) DO NOTHING
    """),
        params,
    )
    prior = db.execute(
        text(f"""
        SELECT request_id,payload FROM geo_core.exp_observations
        WHERE {SCOPE} AND assignment_id=:assignment_id AND query_id=:query_id
              AND repeat_index=:repeat_index
    """),
        params,
    ).one()
    if prior.request_id != request_id or prior.payload != observation.model_dump(
        mode="json"
    ):
        raise ValueError(
            "Logical observation already bound to other request or payload."
        )
    record_attempt(
        db,
        scope,
        request_id,
        attempt,
        status="SUCCEEDED",
        detail="OBSERVATION_COMMITTED",
    )


def record_attempt(db, scope, request_id, attempt, *, status, detail):
    lock(db, f"geo.exp.run:{scope}")
    _, state, _ = current(db, scope)
    if state != RunState.RUNNING:
        raise ValueError("Run is unavailable for collection.")
    params = asdict(scope) | {
        "request": request_id,
        "attempt": attempt,
        "status": status,
        "detail": detail,
    }
    db.execute(
        text(f"""
        INSERT INTO geo_core.exp_attempts ({KEYS},request_id,attempt,status,detail)
        VALUES ({VALUES},:request,:attempt,:status,:detail)
        ON CONFLICT ({KEYS},request_id,attempt) DO NOTHING
    """),
        params,
    )
    prior = db.execute(
        text(f"""
        SELECT status,detail FROM geo_core.exp_attempts
        WHERE {SCOPE} AND request_id=:request AND attempt=:attempt
    """),
        params,
    ).one()
    if tuple(prior) != (status, detail):
        raise ValueError("Attempt identity already bound to another outcome.")


def replay(db: Connection, scope: RunScope) -> list[Observation]:
    current(db, scope)
    rows = db.execute(
        text(f"""
        SELECT payload FROM geo_core.exp_observations WHERE {SCOPE}
        ORDER BY assignment_id,query_id,repeat_index
    """),
        asdict(scope),
    ).scalars()
    return [Observation.model_validate(row) for row in rows]


def settle(db: Connection, scope: RunScope, *, actor: str) -> dict:
    lock(db, f"geo.exp.run:{scope}")
    protocol, state, _ = current(db, scope)
    if state not in {RunState.RUNNING, RunState.ARCHIVED}:
        raise ValueError("Only a running or archived study may be settled or replayed.")
    assigned = db.execute(
        text(f"""
        SELECT assignment_id,family_id FROM geo_core.exp_assignments
        WHERE {SCOPE} AND arm_id IS NOT NULL
    """),
        asdict(scope),
    ).all()
    query_counts = Counter(protocol.query_families.values())
    expected = (
        sum(
            query_counts[row.family_id]
            if query_counts
            else len(protocol.query_versions)
            for row in assigned
        )
        * protocol.repeats
    )
    data = replay(db, scope)
    if len(data) != expected:
        raise ValueError(
            "Settlement requires an explicit observed or missing outcome for each planned observation."
        )
    summary = {
        "preregistration_hash": protocol.preregistration_hash,
        "source": protocol.source,
        "environment": protocol.environment,
        "simulated": protocol.source == "SIMULATED",
        "real_model": protocol.real_model,
        "real_network": False,
        "real_publication": False,
        "customer_authorized_data": False,
        "formal_evidence_allowed": False,
        "assigned": len(assigned),
        "expected": expected,
        "outcomes": dict(Counter(row.state for row in data)),
        "observations_hash": digest([row.model_dump(mode="json") for row in data]),
    }
    if state == RunState.ARCHIVED:
        prior = db.execute(
            text(f"SELECT result_hash,payload FROM geo_core.exp_results WHERE {SCOPE}"),
            asdict(scope),
        ).one()
        if prior.result_hash != digest(summary) or prior.payload != summary:
            raise ValueError("Archived experiment replay differs from its receipt.")
        return summary
    db.execute(
        text(f"""
        INSERT INTO geo_core.exp_results ({KEYS},result_hash,payload)
        VALUES ({VALUES},:hash,CAST(:payload AS jsonb))
    """),
        asdict(scope) | {"hash": digest(summary), "payload": json.dumps(summary)},
    )
    transition(db, scope, RunState.COMPLETED, actor=actor, reason="OUTCOMES_FROZEN")
    transition(db, scope, RunState.ARCHIVED, actor=actor, reason="REPORT_ARCHIVED")
    return summary
