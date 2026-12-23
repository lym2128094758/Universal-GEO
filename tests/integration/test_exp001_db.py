from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4

import pytest
from alembic import command
from alembic.config import Config
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from test_infra_experiment_db import role

from geo.experiments.assignment import CELLS, assign
from geo.experiments.provenance import digest
from geo.experiments.registration import Observation, Protocol, RunState
from geo.infrastructure.db.repos import research_runs as repo


def test_migration_round_trip(db):
    config = Config("alembic.ini")
    command.upgrade(config, "0022_exp_isolated")
    command.downgrade(config, "0021_infra_sim_observations")
    command.upgrade(config, "0022_exp_isolated")
    with db.begin() as conn:
        assert (
            conn.scalar(text("SELECT version_num FROM alembic_version"))
            == "0022_exp_isolated"
        )
        assert conn.scalar(text("SELECT count(*) FROM geo_core.exp_runs")) == 0
        assert (
            conn.scalar(
                text(
                    "SELECT count(*) FROM pg_class WHERE relrowsecurity AND relforcerowsecurity AND relname IN ('exp_runs','exp_events','exp_assignments','exp_observations','exp_attempts','exp_results')"
                )
            )
            == 6
        )


def test_research_run_recovery_rls_and_immutability(wp04):
    project = wp04.project()
    scope = repo.RunScope(wp04.tenants[0], UUID(project["project_id"]), uuid4())
    another = wp04.client.post(
        "/projects", json={"name": "other"}, headers=wp04.headers("other")
    ).json()
    study, stamp = uuid4(), datetime.now(UTC) - timedelta(minutes=1)
    versions = {}
    latest = {}
    for arm in CELLS:
        article = wp04.client.post(
            "/articles/import",
            headers=wp04.headers(f"import-{arm}"),
            json=wp04.import_data(
                project, content=f"experiment fixture {arm}", **latest
            ),
        )
        assert article.status_code == 201, article.json()
        row = article.json()["article"]
        versions[arm] = UUID(row["version_id"])
        latest = {
            "article_id": row["source_article_id"],
            "parent_version_id": row["version_id"],
        }
    family = UUID(row["root_family_id"])
    protocol = Protocol(
        experiment_id=study,
        revision=1,
        creator="operator",
        hypothesis="fixture",
        strategy_versions={},
        executor_version="v1",
        environment="E3",
        source="OFFLINE_LOCAL",
        allocation="within_family",
        families={family: "a"},
        versions={family: versions},
        arms=CELLS,
        query_versions={"q": "v1"},
        query_pool_version="v1",
        platform="local",
        surface_type="local_offline",
        model_version="v1",
        window_start=stamp,
        window_end=stamp + timedelta(days=1),
        primary=("Hit@5",),
        safeguards=("M12",),
        repeats=1,
        minimum_families=1,
        stopping_rule="safety",
        seed=1,
    )
    allocation = assign(
        study, protocol.families, CELLS, mode="within_family", seed=1, assigned_at=stamp
    )
    rows = [
        Observation(
            assignment_id=a.assignment_id,
            article_version_id=versions[a.arm_id],
            query_id="q",
            repeat_index=0,
            state="OBSERVED",
            metrics={"hit": 0},
            artifact_hash=digest(a.arm_id),
        )
        for a in allocation
    ]
    with wp04.db.begin() as conn:
        role(conn, scope)
        repo.register(conn, scope, protocol)
        repo.register(conn, scope, protocol)
        with pytest.raises(ValueError, match="different manifest"):
            repo.register(conn, scope, protocol.model_copy(update={"seed": 2}))
        for state in (
            RunState.REGISTERED,
            RunState.PENDING_APPROVAL,
            RunState.APPROVED,
            RunState.RUNNING,
        ):
            repo.transition(conn, scope, state, actor="reviewer", reason="fixture")
        with pytest.raises(DBAPIError), conn.begin_nested():
            conn.execute(text("UPDATE geo_core.exp_runs SET revision=2"))
        with pytest.raises(DBAPIError), conn.begin_nested():
            conn.execute(
                text(
                    "INSERT INTO geo_core.exp_assignments SELECT tenant_id,project_id,run_id,gen_random_uuid(),gen_random_uuid(),article_version_id,'extra',assigned_at,hold_reason,'deterministic_rule',0.5 FROM geo_core.exp_assignments LIMIT 1"
                )
            )
        repo.record_attempt(
            conn, scope, rows[0].assignment_id, 1, status="FAILED", detail="fixture"
        )
        with pytest.raises(ValueError, match="Attempt identity"), conn.begin_nested():
            repo.record(
                conn, scope, rows[0], request_id=rows[0].assignment_id, attempt=1
            )
        assert not repo.replay(conn, scope)

    def write(row):
        with wp04.db.begin() as conn:
            role(conn, scope)
            repo.record(conn, scope, row, request_id=row.assignment_id, attempt=2)

    with ThreadPoolExecutor(2) as workers:
        list(workers.map(write, [rows[0], rows[0], *rows[1:]]))
    with wp04.db.begin() as conn:
        role(conn, scope)
        assert repo.replay(conn, scope) == sorted(
            rows, key=lambda row: row.assignment_id
        )
        assert (
            conn.scalar(text("SELECT count(*) FROM geo_core.infra_sim_observations"))
            == 0
        )
        repo.transition(
            conn, scope, RunState.PAUSED, actor="reviewer", reason="withdrawal"
        )
        with pytest.raises(ValueError, match="unavailable"):
            repo.record(
                conn, scope, rows[0], request_id=rows[0].assignment_id, attempt=3
            )
        for key, values in (
            ("geo.wp11_project_id", str(another["project_id"])),
            ("geo.tenant_id", str(wp04.tenants[1])),
        ):
            role(conn, scope)
            conn.scalar(
                text("SELECT set_config(:key,:value,true)"),
                {"key": key, "value": values},
            )
            assert (
                conn.scalar(text("SELECT count(*) FROM geo_core.exp_observations")) == 0
            )
        conn.exec_driver_sql("RESET ROLE")
        conn.exec_driver_sql("SET LOCAL ROLE role_discovery_ro")
        with pytest.raises(DBAPIError), conn.begin_nested():
            conn.execute(text("DELETE FROM geo_core.exp_runs"))
    with pytest.raises(DBAPIError, match="Preserve experiment history"):
        command.downgrade(Config("alembic.ini"), "0021_infra_sim_observations")
