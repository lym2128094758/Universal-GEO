"""Recoverable simulator built on the existing isolated experiment repository."""

import hashlib
import json
from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import asdict
from datetime import datetime
from random import Random

from sqlalchemy import text
from sqlalchemy.engine import Connection

from geo.experiments.design import Design, Phase, SimObservation, prereg_hash
from geo.experiments.statistics import factorial_interaction, unit_means
from geo.infrastructure.db.repos.experiment_observations import (
    assignment,
    guard,
    notice,
    observations,
    store_observation,
)
from geo.infrastructure.db.repos.isolated_experiments import (
    WHERE,
    Scope,
    assign,
    current,
    register,
    transition,
)
from geo.infrastructure.db.repos.plan_repo import lock
from geo.infrastructure.llm.budget import tenant_connection


@contextmanager
def session(engine, scope: Scope) -> Iterator[Connection]:
    with tenant_connection(engine, scope.tenant_id) as db:
        db.execute(
            text("SELECT set_config('geo.wp11_project_id',:project,true)"),
            {"project": str(scope.project_id)},
        )
        yield db


def start(db: Connection, scope: Scope, actor: str, now: datetime) -> str:
    lock(db, f"geo.infra.experiment:{scope}")
    row = current(db, scope)
    design = Design.model_validate(row["config"])
    if row["phase"] not in {Phase.READY, Phase.PAUSED, Phase.RUNNING}:
        raise ValueError("Experiment cannot start from this phase.")
    if code := guard(db, scope, design, now):
        notice(db, scope, row["phase"], code, now)
        return code
    if row["phase"] != Phase.RUNNING:
        transition(db, scope, Phase.RUNNING, actor, "SIMULATION_START_OR_RESUME")
    return "RUNNING"


def mock_observation(design, unit, query, repeat, cell, now, *, probabilities):
    rng = Random(f"{design.seed}:observation:{unit}:{query}:{repeat}")
    # This version uses a uniform Bernoulli draw, not the historical mixture threshold.
    cited = rng.random() < probabilities[cell]
    return SimObservation(
        family_id=unit,
        query_family=query,
        arm_id=cell,
        platform=design.platforms[0],
        surface="consumer_web",
        product_version="synthetic-r1-v1",
        repeat_index=repeat,
        captured_at=now,
        state="observed",
        web_search=True,
        target_cited=cited,
        citation_rank=1 if cited else None,
        fact_safe=True,
    )


def execute_mock(
    engine,
    scope: Scope,
    unit,
    query,
    repeat: int,
    now: datetime,
    mock_backend,
    *,
    completed_clock=None,
) -> str:
    """Check before making a proposal and again before writing it."""
    with session(engine, scope) as db:
        row = current(db, scope)
        cell = assignment(db, scope, unit)["arm_id"]
        design = Design.model_validate(row["config"])
        reason = (
            guard(db, scope, design, now, arm=cell)
            if row["phase"] == Phase.RUNNING
            else "EXPERIMENT_PAUSED"
            if row["phase"] == Phase.PAUSED
            else "EXPERIMENT_NOT_RUNNING"
        )
        if reason:
            notice(db, scope, row["phase"], reason, now)
            return reason
    candidate = mock_backend(design, unit, query, repeat, cell, now)
    if (
        candidate.family_id,
        candidate.query_family,
        candidate.repeat_index,
        candidate.arm_id,
    ) != (unit, query, repeat, cell):
        raise ValueError("Mock response escaped the assigned observation key.")
    completed = completed_clock() if completed_clock is not None else now
    with session(engine, scope) as db:
        return store_observation(db, scope, candidate, completed)


def summarize(records: list[SimObservation]) -> dict:
    report = unit_means(records)
    cards = report.pop("units")
    payload = [row.model_dump(mode="json") for row in records]
    digest = hashlib.sha256(json.dumps(payload, sort_keys=True).encode()).hexdigest()
    return report | {
        "source": "SIMULATED",
        "query_families": len({r.query_family for r in records}),
        "units_by_arm": {arm: len(units) for arm, units in cards.items()},
        "factorial_interaction": factorial_interaction(report["arm_means"])
        if set(cards) == {"G00", "G01", "G10", "G11"}
        else None,
        "observations_sha256": digest,
    }


def settle(db: Connection, scope: Scope, actor: str) -> dict:
    lock(db, f"geo.infra.experiment:{scope}")
    row = current(db, scope)
    if row["phase"] == Phase.ARCHIVED:
        return replay(db, scope)
    while (phase := Phase(row["phase"])) in {
        Phase.RUNNING,
        Phase.PAUSED,
        Phase.STOPPED,
        Phase.COLLECTING,
    }:
        target = {
            Phase.RUNNING: Phase.STOPPED,
            Phase.PAUSED: Phase.STOPPED,
            Phase.STOPPED: Phase.COLLECTING,
            Phase.COLLECTING: Phase.ANALYZING,
        }[phase]
        row = transition(db, scope, target, actor, "SIMULATION_CLOSE")
    if row["phase"] == Phase.ANALYZING:
        summary = summarize(observations(db, scope))
        design = Design.model_validate(row["config"])
        if summary["effective_units"] < design.minimum_units:
            raise ValueError("Preregistered minimum effective sample is unavailable.")
        if set(summary["units_by_arm"]) != {arm.arm_id for arm in design.arms}:
            raise ValueError("One or more preregistered arms have no valid outcomes.")
        db.execute(
            text("""
            INSERT INTO geo_core.infra_sim_analysis(tenant_id,project_id,experiment_id,preregistration_hash,summary)
            VALUES (:tenant_id,:project_id,:experiment_id,:digest,CAST(:summary AS jsonb))
        """),
            asdict(scope)
            | {"digest": row["preregistration_hash"], "summary": json.dumps(summary)},
        )
        transition(db, scope, Phase.SETTLED, actor, "SIMULATION_ANALYSIS_COMPLETE")
    transition(db, scope, Phase.ARCHIVED, actor, "SIMULATION_ARCHIVE")
    return replay(db, scope)


def replay(db: Connection, scope: Scope) -> dict:
    row = current(db, scope)
    archived = (
        db.execute(
            text(f"""
        SELECT preregistration_hash,summary FROM geo_core.infra_sim_analysis WHERE {WHERE}
    """),
            asdict(scope),
        )
        .mappings()
        .one()
    )
    same = archived["preregistration_hash"] == row[
        "preregistration_hash"
    ] == prereg_hash(Design.model_validate(row["config"])) and archived[
        "summary"
    ] == summarize(observations(db, scope))
    return {
        "phase": row["phase"],
        "preregistration_hash": archived["preregistration_hash"],
        "replay_matches": same,
        "summary": archived["summary"],
    }


def prepare(
    db: Connection,
    scope: Scope,
    design: Design,
    author: str,
    reviewer: str,
    now: datetime,
) -> None:
    if design.unit_bindings is None:
        raise ValueError("Runner needs preregistered pairing or stratum metadata.")
    lock(db, f"geo.infra.experiment:{scope}")
    existing = db.scalar(
        text(f"SELECT config FROM geo_core.infra_sim_experiments WHERE {WHERE}"),
        asdict(scope),
    )
    if existing is None:
        register(db, scope, design, author)
    elif prereg_hash(Design.model_validate(existing)) != prereg_hash(design):
        raise ValueError("Experiment version is already preregistered.")
    phase = current(db, scope)["phase"]
    for previous, target in (
        (Phase.DRAFT, Phase.REGISTERED),
        (Phase.REGISTERED, Phase.APPROVED),
        (Phase.APPROVED, Phase.READY),
    ):
        if phase == previous:
            phase = transition(
                db,
                scope,
                target,
                reviewer if target == Phase.APPROVED else author,
                "SIMULATION_PREPARE",
            )["phase"]
    if (
        phase in {Phase.READY, Phase.RUNNING}
        and start(db, scope, reviewer, now) == "RUNNING"
    ):
        for unit in design.unit_bindings:
            assign(
                db,
                scope,
                unit.family,
                stratum=unit.stratum,
                pair=unit.pair,
                side=unit.side,
            )
