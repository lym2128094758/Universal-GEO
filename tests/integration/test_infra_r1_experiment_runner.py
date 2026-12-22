import json
import os
from datetime import UTC, datetime, timedelta
from functools import partial
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text

from geo.experiments.design import Arm, Design, Phase, UnitBinding
from geo.experiments.runner import (
    execute_mock,
    mock_observation,
    prepare,
    replay,
    session,
    settle,
    start,
)
from geo.infrastructure.db.repos.experiment_observations import (
    guard,
    observations,
    store_observation,
)
from geo.infrastructure.db.repos.isolated_experiments import (
    Scope,
    assign,
    current,
    transition,
)


def fixture_design(t, *, policy_arms=False):
    families = tuple(UUID(int=i) for i in range(1, 65))
    return Design(
        version="r1",
        name="R1 factorial isolated",
        question="Synthetic interaction",
        hypothesis="Interaction survives independent grouping",
        primary=("M04",),
        safeguards=("M12",),
        allocation="factorial_2x2",
        seed=20261223,
        arms=tuple(
            Arm(
                arm_id=cell,
                kind="original" if cell == "G00" else "strategy",
                strategy_versions=(("STR_CORE_0001", "1.0.0"),)
                if cell != "G00" and policy_arms
                else (),
            )
            for cell in ("G00", "G01", "G10", "G11")
        ),
        article_families=families,
        query_families=(UUID(int=100), UUID(int=101)),
        unit_bindings=tuple(UnitBinding(family=f) for f in families),
        platforms=("deepseek",),
        starts_at=t - timedelta(days=1),
        ends_at=t + timedelta(days=1),
        budget_cny=0,
        minimum_units=32,
        stopping_rule="stop on authorization failure",
        exclusion_rule="missing outcomes stay missing",
        analysis="family average and 2x2 interaction",
    )


BACKEND = partial(
    mock_observation, probabilities={"G00": 0.30, "G01": 0.54, "G10": 0.58, "G11": 0.84}
)


def set_policy(engine, tenant, revision, t, *, issue=None, until=None):
    with engine.begin() as db:
        db.execute(
            text("""
            INSERT INTO geo_core.strategy_use_policies(
              tenant_id,strategy_id,strategy_version,platform_id,policy_version,valid_from,valid_until,
              recorded_at,last_verified_at,suspension_reason,source_reference
            ) VALUES (:tenant,'STR_CORE_0001','1.0.0','deepseek',:version,
              :now-interval '1 day',:until,:now,:now,:issue,'INFRA R1 isolated fixture')
        """),
            {
                "tenant": tenant,
                "version": revision,
                "now": t,
                "until": until or t + timedelta(days=1),
                "issue": issue,
            },
        )


def test_db_factorial_end_to_end_archive_and_replay(wp04):
    now = datetime(2026, 12, 23, tzinfo=UTC)
    scope = Scope(wp04.tenants[0], UUID(wp04.project()["project_id"]), uuid4())
    design = fixture_design(now)
    with session(wp04.db, scope) as db:
        prepare(db, scope, design, "synthetic-author", "independent-test-reviewer", now)
        with pytest.raises(ValueError, match="preregistered"):
            prepare(
                db,
                scope,
                design.model_copy(update={"seed": 1}),
                "synthetic-author",
                "independent-test-reviewer",
                now,
            )
        assignment_rows = list(
            db.execute(
                text("""SELECT family_id,arm_id,allocation_probability
            FROM geo_core.infra_sim_assignments ORDER BY family_id""")
            ).mappings()
        )
    assert len(assignment_rows) == 64
    assert {a["arm_id"] for a in assignment_rows} == {"G00", "G01", "G10", "G11"}
    assert all(a["allocation_probability"] == 0.25 for a in assignment_rows)
    first = assignment_rows[0]
    with (
        pytest.raises(RuntimeError, match="simulated interruption"),
        session(wp04.db, scope) as db,
    ):
        store_observation(
            db,
            scope,
            BACKEND(
                design,
                first["family_id"],
                design.query_families[0],
                0,
                first["arm_id"],
                now,
            ),
            now,
        )
        raise RuntimeError("simulated interruption")
    with session(wp04.db, scope) as db:
        assert not observations(db, scope)
    for chunk in (assignment_rows[:32], assignment_rows[32:]):
        with session(wp04.db, scope) as db:
            # A fresh transaction repeats preparation without moving any family.
            prepare(
                db, scope, design, "synthetic-author", "independent-test-reviewer", now
            )
        for item in chunk:
            for query in design.query_families:
                for repeat in (0, 1):
                    key = item["family_id"], query, repeat
                    assert execute_mock(wp04.db, scope, *key, now, BACKEND) == "STORED"
                    assert (
                        execute_mock(wp04.db, scope, *key, now, BACKEND) == "REPLAYED"
                    )
    with session(wp04.db, scope) as db:
        transition(
            db, scope, Phase.PAUSED, "independent-test-reviewer", "CLOSE_AFTER_PAUSE"
        )
        final = settle(db, scope, "independent-test-reviewer")
        facts = [r.model_dump(mode="json") for r in observations(db, scope)]
        history = list(
            db.execute(
                text(
                    "SELECT phase,actor,reason,preregistration_hash FROM geo_core.infra_sim_experiment_events ORDER BY revision"
                )
            ).mappings()
        )
        assert (
            replay(db, scope) == settle(db, scope, "independent-test-reviewer") == final
        )
        assert final["phase"] == "ARCHIVED" and final["replay_matches"]
        assert final["summary"]["repeat_observations"] == 256
        assert (
            final["summary"]["effective_units"] == 64
            and final["summary"]["query_families"] == 2
        )
    with session(
        wp04.db, Scope(wp04.tenants[1], scope.project_id, scope.experiment_id)
    ) as db:
        assert (
            observations(
                db, Scope(wp04.tenants[1], scope.project_id, scope.experiment_id)
            )
            == []
        )
    if output := os.getenv("GEO_INFRA_R1_EXPERIMENT"):
        path = Path(output)
        path.parent.mkdir(exist_ok=True, parents=True)
        path.write_text(
            json.dumps(
                {
                    "design": design.model_dump(mode="json"),
                    "assignments": [dict(x) for x in assignment_rows],
                    "state_events": [dict(x) for x in history],
                    "observations": facts,
                    "final": final,
                },
                ensure_ascii=False,
                default=str,
                indent=2,
            ),
            encoding="utf-8",
        )


def test_strategy_pause_expiry_revoke_and_experiment_pause(wp04):
    base = datetime(2026, 12, 23, tzinfo=UTC)
    scope = Scope(wp04.tenants[0], UUID(wp04.project()["project_id"]), uuid4())
    design = fixture_design(base, policy_arms=True)
    set_policy(wp04.db, scope.tenant_id, 1, base, issue="EMERGENCY_SUSPENSION")
    with session(wp04.db, scope) as db:
        prepare(db, scope, design, "author", "independent-reviewer", base)
        assert current(db, scope)["phase"] == Phase.READY
        historical = design.arms[1].model_copy(
            update={"strategy_versions": (("STR_CORE_0001", "0.0.0"),)}
        )
        replacement_design = design.model_copy(update={"arms": (historical,)})
        assert guard(db, scope, replacement_design, base) == "STRATEGY_VERSION_REPLACED"

    t = base + timedelta(seconds=1)
    set_policy(wp04.db, scope.tenant_id, 2, t)
    with session(wp04.db, scope) as db:
        prepare(db, scope, design, "author", "independent-reviewer", t)
        unit = db.scalar(
            text(
                "SELECT family_id FROM geo_core.infra_sim_assignments WHERE arm_id<>'G00' LIMIT 1"
            )
        )
    q = UUID(int=100)
    assert execute_mock(wp04.db, scope, unit, q, 0, t, BACKEND) == "STORED"
    newer = t + timedelta(seconds=1)
    set_policy(wp04.db, scope.tenant_id, 3, newer, issue="EMERGENCY_SUSPENSION")
    assert (
        execute_mock(wp04.db, scope, unit, q, 1, newer, BACKEND) == "STRATEGY_SUSPENDED"
    )
    resumed = newer + timedelta(seconds=1)
    set_policy(wp04.db, scope.tenant_id, 4, resumed)
    with session(wp04.db, scope) as db:
        transition(db, scope, Phase.PAUSED, "reviewer", "MANUAL_EXPERIMENT_PAUSE")
    assert (
        execute_mock(wp04.db, scope, unit, q, 1, resumed, BACKEND)
        == "EXPERIMENT_PAUSED"
    )
    with session(wp04.db, scope) as db:
        assert start(db, scope, "reviewer", resumed) == "RUNNING"
    revoked = resumed + timedelta(seconds=1)

    def revoke(*args):
        proposal = BACKEND(*args)
        set_policy(wp04.db, scope.tenant_id, 5, revoked, issue="CONSENT_REVOKED")
        return proposal

    assert (
        execute_mock(
            wp04.db, scope, unit, q, 1, resumed, revoke, completed_clock=lambda: revoked
        )
        == "AUTHORIZATION_REVOKED"
    )
    expires = revoked + timedelta(seconds=2)
    set_policy(
        wp04.db, scope.tenant_id, 6, revoked + timedelta(seconds=1), until=expires
    )
    with session(wp04.db, scope) as db:
        row = assign(db, scope, unit)
        transition(db, scope, Phase.STOPPED, "reviewer", "STOP")
        transition(db, scope, Phase.COLLECTING, "reviewer", "COLLECT")
        assert (
            store_observation(
                db, scope, BACKEND(design, unit, q, 1, row["arm_id"], expires), expires
            )
            == "STRATEGY_EXPIRED"
        )
        assert len(observations(db, scope)) == 1
        assert set(db.scalars(text("SELECT reason FROM geo_core.infra_sim_holds"))) == {
            "STRATEGY_SUSPENDED",
            "EXPERIMENT_PAUSED",
            "AUTHORIZATION_REVOKED",
            "STRATEGY_EXPIRED",
        }
        with pytest.raises(ValueError, match="minimum"), db.begin_nested():
            settle(db, scope, "reviewer")
        assert current(db, scope)["phase"] == Phase.COLLECTING
