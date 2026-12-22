"""Serialize state and allocations for a trusted isolated project session."""

from dataclasses import asdict, dataclass
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection

from geo.experiments.design import EDGES, STATUS, Design, Phase, allocate, prereg_hash
from geo.infrastructure.db.repos.plan_repo import lock


@dataclass(frozen=True)
class Scope:
    tenant_id: UUID
    project_id: UUID
    experiment_id: UUID


WHERE = (
    "tenant_id=:tenant_id AND project_id=:project_id AND experiment_id=:experiment_id"
)


def current(db: Connection, scope: Scope) -> dict:
    row = (
        db.execute(
            text(f"""
        SELECT e.phase,e.revision,e.preregistration_hash,x.config,x.created_by
        FROM geo_core.infra_sim_experiment_events e JOIN geo_core.infra_sim_experiments x
            USING (tenant_id,project_id,experiment_id)
        WHERE {WHERE} ORDER BY e.revision DESC LIMIT 1
    """),
            asdict(scope),
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise ValueError("Experiment is unavailable in this project.")
    return dict(row) | {"status": STATUS[Phase(row["phase"])]}


def _append(
    db: Connection,
    scope: Scope,
    revision: int,
    phase: Phase,
    actor: str,
    reason: str,
    digest: str | None,
):
    db.execute(
        text("""
        INSERT INTO geo_core.infra_sim_experiment_events
          (tenant_id,project_id,experiment_id,revision,phase,actor,reason,preregistration_hash)
        VALUES (:tenant_id,:project_id,:experiment_id,:revision,:phase,:actor,:reason,:digest)
    """),
        asdict(scope)
        | {
            "revision": revision,
            "phase": phase.value,
            "actor": actor,
            "reason": reason,
            "digest": digest,
        },
    )


def register(db: Connection, scope: Scope, design: Design, actor: str) -> None:
    db.execute(
        text("""
        INSERT INTO geo_core.infra_sim_experiments
          (tenant_id,project_id,experiment_id,config,created_by)
        VALUES (:tenant_id,:project_id,:experiment_id,CAST(:config AS jsonb),:actor)
    """),
        asdict(scope) | {"config": design.model_dump_json(), "actor": actor},
    )
    _append(db, scope, 1, Phase.DRAFT, actor, "CREATE_ISOLATED_EXPERIMENT", None)


def transition(
    db: Connection, scope: Scope, target: Phase, actor: str, reason: str
) -> dict:
    lock(db, f"geo.infra.experiment:{scope}")
    row = current(db, scope)
    if target not in EDGES.get(Phase(row["phase"]), set()):
        raise ValueError("Invalid experiment transition.")
    if target == Phase.APPROVED and actor == row["created_by"]:
        raise ValueError("Approval must come from an independent reviewer.")
    expected = prereg_hash(Design.model_validate(row["config"]))
    if row["preregistration_hash"] not in (None, expected):
        raise ValueError("Preregistration integrity check failed.")
    _append(db, scope, row["revision"] + 1, target, actor, reason, expected)
    return current(db, scope)


def assign(
    db: Connection,
    scope: Scope,
    family: UUID,
    *,
    stratum: str = "",
    pair: UUID | None = None,
    side: int | None = None,
) -> dict:
    lock(db, f"geo.infra.experiment:{scope}")
    row = current(db, scope)
    design = Design.model_validate(row["config"])
    if row["preregistration_hash"] != prereg_hash(design):
        raise ValueError("Preregistration integrity check failed.")
    arm, probability = allocate(design, family, stratum, pair, side)
    params = asdict(scope) | {
        "family": family,
        "stratum": stratum,
        "pair": pair,
        "side": side,
        "arm": arm,
        "p": probability,
    }
    existing = (
        db.execute(
            text(f"""
        SELECT arm_id,allocation_probability,stratum,pair_id,pair_side
        FROM geo_core.infra_sim_assignments WHERE {WHERE} AND family_id=:family
    """),
            params,
        )
        .mappings()
        .one_or_none()
    )
    if existing is not None:
        if (existing["stratum"], existing["pair_id"], existing["pair_side"]) != (
            stratum,
            pair,
            side,
        ):
            raise ValueError("A family cannot be reassigned.")
        return dict(existing)
    if row["phase"] != Phase.RUNNING:
        raise ValueError("Only running simulations may allocate units.")
    return dict(
        db.execute(
            text("""
        INSERT INTO geo_core.infra_sim_assignments
            (tenant_id,project_id,experiment_id,family_id,arm_id,allocation_probability,stratum,pair_id,pair_side)
        VALUES (:tenant_id,:project_id,:experiment_id,:family,:arm,:p,:stratum,:pair,:side)
        RETURNING arm_id,allocation_probability,stratum,pair_id,pair_side
    """),
            params,
        )
        .mappings()
        .one()
    )
