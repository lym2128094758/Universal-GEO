from concurrent.futures import ThreadPoolExecutor
from datetime import UTC, datetime, timedelta
from uuid import UUID, uuid4, uuid5

import pytest
from sqlalchemy import text

from geo.experiments.assignment import CELLS
from geo.experiments.provenance import digest
from geo.experiments.registration import Observation, Protocol, RunState
from geo.experiments.runner import session
from geo.infrastructure.db.repos import research_runs as ledger


def import_versions(wp04, project, title, versions):
    views = {}
    for cell, body in versions.items():
        data = wp04.import_data(
            project, title=title, input_format="markdown", content=body
        )
        if views:
            data["parent_version_id"] = next(reversed(views.values()))["version_id"]
            data["article_id"] = views["G00"]["source_article_id"]
        response = wp04.client.post(
            "/articles/import",
            json=data,
            headers=wp04.headers(digest([title, cell])[:40]),
        )
        assert response.status_code == 201, response.json()
        views[cell] = response.json()["article"]
    return UUID(views["G00"]["root_family_id"]), {
        k: UUID(x["version_id"]) for k, x in views.items()
    }


def configure(
    scope,
    families,
    versions,
    query_families,
    environment,
    source,
    *,
    manifest_hash=None,
    model_version=None,
):
    now = datetime.now(UTC)
    return Protocol(
        experiment_id=uuid5(scope.run_id, "protocol"),
        revision=1,
        creator="fixture-owner",
        hypothesis="Isolated retrieval and observed source preservation",
        strategy_versions={},
        executor_version="pilot-research-v1",
        environment=environment,
        source=source,
        allocation="within_family",
        families=families,
        versions=versions,
        arms=CELLS,
        query_versions=dict.fromkeys(query_families, "v1"),
        query_families=query_families,
        query_pool_version="pilot001-a-v1",
        platform="local_rag",
        surface_type="local_offline",
        model_version=model_version or "explicit-profile",
        real_model=model_version is not None,
        window_start=now - timedelta(minutes=1),
        window_end=now + timedelta(hours=2),
        primary=("PILOT_RECALL",),
        safeguards=("M12",),
        repeats=1,
        minimum_families=len(families),
        stopping_rule="Preserve failed and missing attempts; no external traffic",
        seed=42,
        manifest_artifact_hash=manifest_hash,
    )


def approve(db, scope, p):
    ledger.register(db, scope, p)
    for status in (
        RunState.REGISTERED,
        RunState.PENDING_APPROVAL,
        RunState.APPROVED,
        RunState.RUNNING,
    ):
        ledger.transition(
            db, scope, status, actor="independent-reviewer", reason="ISOLATED_TEST"
        )


def test_exp001_db_idempotency_scope_recovery_and_replay(wp04):
    project = wp04.project()
    scope = ledger.RunScope(wp04.tenants[0], UUID(project["project_id"]), uuid4())
    family, versions = import_versions(
        wp04,
        project,
        "设备测例",
        {cell: f"# 设备测例\n\n保留人工标签。版式登记 {cell}。\n" for cell in CELLS},
    )
    proto = configure(
        scope, {family: "fixture"}, {family: versions}, {"q": family}, "E0", "SIMULATED"
    )
    with session(wp04.db, scope) as db:
        approve(db, scope, proto)
        ledger.register(db, scope, proto)
        with pytest.raises(ValueError, match="different manifest"):
            ledger.register(db, scope, proto.model_copy(update={"seed": 1}))
        targets = db.execute(
            text(
                "SELECT assignment_id,article_version_id FROM geo_core.exp_assignments ORDER BY arm_id"
            )
        ).all()
        assert len(targets) == 4
    shots = [
        Observation(
            assignment_id=row.assignment_id,
            article_version_id=row.article_version_id,
            query_id="q",
            repeat_index=0,
            state="OBSERVED",
            artifact_hash=digest(["synthetic", str(row.assignment_id)]),
            metrics={"engineering": 1},
        )
        for row in targets
    ]
    first = shots[0]
    request = uuid5(first.assignment_id, "q")
    with session(wp04.db, scope) as db:
        ledger.record_attempt(
            db, scope, request, 1, status="FAILED", detail="SYNTHETIC_BATCH_FAILURE"
        )
    with pytest.raises(RuntimeError, match="rollback"), session(wp04.db, scope) as db:
        ledger.record(db, scope, first, request_id=request, attempt=2)
        raise RuntimeError("rollback")
    with session(wp04.db, scope) as db:
        assert ledger.replay(db, scope) == []
        ledger.transition(
            db, scope, RunState.PAUSED, actor="reviewer", reason="AUTHORIZATION_HOLD"
        )
        with pytest.raises(ValueError, match="unavailable"):
            ledger.record(db, scope, first, request_id=request, attempt=2)
        ledger.transition(
            db, scope, RunState.RUNNING, actor="reviewer", reason="REVIEWED_RESUME"
        )

    def write(row):
        with session(wp04.db, scope) as db:
            ledger.record(
                db,
                scope,
                row,
                request_id=uuid5(row.assignment_id, "q"),
                attempt=2 if row == first else 1,
            )

    with ThreadPoolExecutor(max_workers=3) as pool:
        list(pool.map(write, [*shots, first, first]))
    with session(wp04.db, scope) as db:
        assert len(ledger.replay(db, scope)) == 4
        assert (
            len(db.execute(text("SELECT request_id FROM geo_core.exp_attempts")).all())
            == 5
        )
        expected = ledger.settle(db, scope, actor="reviewer")
        assert ledger.settle(db, scope, actor="reviewer") == expected
        assert expected["expected"] == 4 and expected["source"] == "SIMULATED"
    for foreign in (
        ledger.RunScope(wp04.tenants[1], scope.project_id, scope.run_id),
        ledger.RunScope(wp04.tenants[0], uuid4(), scope.run_id),
    ):
        with (
            session(wp04.db, foreign) as db,
            pytest.raises(ValueError, match="unavailable"),
        ):
            ledger.replay(db, foreign)
