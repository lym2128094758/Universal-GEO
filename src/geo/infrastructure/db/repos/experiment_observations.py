"""Point-in-time repository for append-only, simulated observations."""

from dataclasses import asdict
from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection

from geo.experiments.design import Design, Phase, SimObservation, prereg_hash
from geo.infrastructure.db.repos.isolated_experiments import WHERE, Scope, current
from geo.infrastructure.db.repos.plan_repo import lock
from geo.infrastructure.db.repos.strategy_repo import read_policy
from geo.strategies.lifecycle import freshness


def guard(
    db: Connection,
    scope: Scope,
    design: Design,
    now: datetime,
    *,
    arm: str | None = None,
) -> str | None:
    if now.utcoffset() is None:
        raise ValueError("Execution gate needs an aware time.")
    for cell in design.arms:
        if arm is not None and arm != cell.arm_id:
            continue
        for strategy, version in cell.strategy_versions:
            state = db.execute(
                text("""
                SELECT strategy_version,lifecycle_status FROM geo_core.geo_strategies
                WHERE strategy_id=:strategy ORDER BY version_num DESC LIMIT 1
            """),
                {"strategy": strategy},
            ).one_or_none()
            if not state or state.strategy_version != version:
                return "STRATEGY_VERSION_REPLACED"
            if not state.lifecycle_status.startswith("S2_"):
                return "STRATEGY_LIFECYCLE_UNAVAILABLE"
            for platform in design.platforms:
                policy = read_policy(
                    db, scope.tenant_id, strategy, version, platform, now
                )
                if policy and (issues := freshness(policy, now, cell.model_version)):
                    if "CONSENT_REVOKED" in issues:
                        return "AUTHORIZATION_REVOKED"
                    if "EMERGENCY_SUSPENSION" in issues:
                        return "STRATEGY_SUSPENDED"
                    if "EXPIRED_AUTHORIZATION" in issues:
                        return "STRATEGY_EXPIRED"
                    return "STRATEGY_POLICY_NOT_CURRENT"
    return None


def notice(
    db: Connection, scope: Scope, phase: str, reason: str, now: datetime
) -> None:
    db.execute(
        text("""
        INSERT INTO geo_core.infra_sim_holds(tenant_id,project_id,experiment_id,phase,reason,observed_at)
        VALUES (:tenant_id,:project_id,:experiment_id,:phase,:reason,:now)
    """),
        asdict(scope) | {"phase": phase, "reason": reason, "now": now},
    )


def assignment(db: Connection, scope: Scope, family: UUID) -> dict:
    row = (
        db.execute(
            text(f"""
        SELECT arm_id,allocation_probability,stratum,pair_id,pair_side
        FROM geo_core.infra_sim_assignments WHERE {WHERE} AND family_id=:family
    """),
            asdict(scope) | {"family": family},
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise ValueError("No official simulated allocation for the family.")
    return dict(row)


def store_observation(
    db: Connection,
    scope: Scope,
    observation: SimObservation,
    now: datetime,
) -> str:
    lock(db, f"geo.infra.experiment:{scope}")
    params = asdict(scope) | {
        "family": observation.family_id,
        "query": observation.query_family,
        "repeat": observation.repeat_index,
        "payload": observation.model_dump_json(),
    }
    existing = db.scalar(
        text(f"""
        SELECT payload FROM geo_core.infra_sim_observations WHERE {WHERE}
        AND family_id=:family AND query_family=:query AND repeat_index=:repeat
    """),
        params,
    )
    if existing is not None:
        if existing != observation.model_dump(mode="json"):
            raise ValueError("Observation identity already binds a different result.")
        return "REPLAYED"
    row = current(db, scope)
    design = Design.model_validate(row["config"])
    if row["preregistration_hash"] != prereg_hash(design):
        raise ValueError("Preregistration changed.")
    allocated = assignment(db, scope, observation.family_id)
    if (
        observation.arm_id != allocated["arm_id"]
        or observation.query_family not in design.query_families
        or observation.platform not in design.platforms
        or not design.starts_at <= observation.captured_at < design.ends_at
        or observation.captured_at > now
    ):
        raise ValueError(
            "Observation is outside its preregistered allocation or window."
        )
    reason = (
        guard(db, scope, design, now, arm=observation.arm_id)
        if row["phase"] in {Phase.RUNNING, Phase.COLLECTING}
        else "EXPERIMENT_PAUSED"
        if row["phase"] == Phase.PAUSED
        else "EXPERIMENT_NOT_COLLECTING"
    )
    if reason:
        notice(db, scope, row["phase"], reason, now)
        return reason
    db.execute(
        text("""
        INSERT INTO geo_core.infra_sim_observations
          (tenant_id,project_id,experiment_id,family_id,query_family,repeat_index,payload)
        VALUES (:tenant_id,:project_id,:experiment_id,:family,:query,:repeat,CAST(:payload AS jsonb))
    """),
        params,
    )
    return "STORED"


def observations(db: Connection, scope: Scope) -> list[SimObservation]:
    return [
        SimObservation.model_validate(row)
        for row in db.scalars(
            text(f"""
        SELECT payload FROM geo_core.infra_sim_observations WHERE {WHERE}
        ORDER BY family_id,query_family,repeat_index
    """),
            asdict(scope),
        )
    ]
