from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text

from geo.experiments.design import Arm, Design, Phase
from geo.infrastructure.db.repos.isolated_experiments import (
    Scope,
    assign,
    current,
    register,
    transition,
)


def design():
    now = datetime(2026, 12, 23, tzinfo=UTC)
    return Design(
        version="1",
        name="simulated",
        question="difference",
        hypothesis="A equals B",
        primary=("M04",),
        safeguards=("M12",),
        allocation="stratified",
        seed=42,
        arms=(Arm(arm_id="G00", kind="original"), Arm(arm_id="G10", kind="strategy")),
        article_families=tuple(UUID(int=i) for i in range(1, 41)),
        query_families=(UUID(int=1),),
        platforms=("deepseek",),
        starts_at=now,
        ends_at=now + timedelta(days=2),
        minimum_units=10,
        budget_cny=0,
        stopping_rule="safety",
        exclusion_rule="not available",
        analysis="family bootstrap",
    )


def role(db, scope):
    db.execute(text("SET LOCAL ROLE role_prod_app"))
    db.execute(
        text(
            "SELECT set_config('geo.tenant_id',:t,true),set_config('geo.wp11_project_id',:p,true)"
        ),
        {"t": str(scope.tenant_id), "p": str(scope.project_id)},
    )


def test_experiment_assignment_pause_audit_and_scope(wp04):
    d = design()
    scope = Scope(wp04.tenants[0], UUID(wp04.project()["project_id"]), uuid4())
    with wp04.db.begin() as db:
        role(db, scope)
        register(db, scope, d, "author")
        transition(db, scope, Phase.REGISTERED, "author", "fixed prereg")
        with pytest.raises(ValueError, match="independent"):
            transition(db, scope, Phase.APPROVED, "author", "forbidden")
        for phase in (Phase.APPROVED, Phase.READY, Phase.RUNNING, Phase.PAUSED):
            transition(db, scope, phase, "reviewer", "isolated fixture")
        with pytest.raises(ValueError, match="running"):
            assign(db, scope, d.article_families[0], stratum="industry")
        transition(db, scope, Phase.RUNNING, "reviewer", "resume fixture")

    def work(_):
        with wp04.db.begin() as db:
            role(db, scope)
            return assign(db, scope, d.article_families[0], stratum="industry")

    with ThreadPoolExecutor(2) as pool:
        outcomes = list(pool.map(work, range(2)))
    assert outcomes[0] == outcomes[1] and outcomes[0]["allocation_probability"] == 0.5
    with wp04.db.begin() as db:
        role(db, scope)
        assert (
            db.scalar(text("SELECT count(*) FROM geo_core.infra_sim_assignments")) == 1
        )
        with pytest.raises(ValueError, match="reassigned"):
            assign(db, scope, d.article_families[0], stratum="different")
        for phase in (
            Phase.STOPPED,
            Phase.COLLECTING,
            Phase.ANALYZING,
            Phase.SETTLED,
            Phase.ARCHIVED,
        ):
            transition(db, scope, phase, "reviewer", "isolated fixture")
        assert current(db, scope)["status"] == "EXP_ARCHIVED"
        db.execute(
            text("SELECT set_config('geo.tenant_id',:t,true)"),
            {"t": str(wp04.tenants[1])},
        )
        assert (
            db.scalar(text("SELECT count(*) FROM geo_core.infra_sim_assignments")) == 0
        )
        with pytest.raises(ValueError, match="unavailable"):
            current(db, scope)
