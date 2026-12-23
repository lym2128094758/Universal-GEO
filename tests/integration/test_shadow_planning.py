"""Exercise persistence and formal receipt reads against isolated PostgreSQL."""

import json
import os
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from test_geo_exec001_pipeline import actor, decision, execute, setup

from geo.decision.shadow_inventory import DecisionOffers, receipt_candidate
from geo.decision.shadow_models import ArticleState, Assessment, Budget, Feature, Kind
from geo.decision.shadow_planner import Method, Objective, Ports, parse_state, run
from geo.infrastructure.db.repos import shadow_planning
from geo.infrastructure.llm.budget import tenant_connection

_ = actor
SOURCE = Path("configs/benchmark/geo_exec001_education.md")


@contextmanager
def scoped(wp04, tenant, project):
    with tenant_connection(wp04.db, tenant) as db:
        db.execute(
            text("SELECT set_config('geo.wp11_project_id', :scope, true)"),
            {"scope": str(project)},
        )
        yield db


def root_for(project, tenant, article, source):
    return ArticleState(
        tenant_id=tenant,
        project_id=UUID(project["project_id"]),
        original_version=UUID(article["version_id"]),
        current_version=UUID(article["version_id"]),
        original_sha256=sha256(source.encode()).hexdigest(),
        content=source,
        query="有哪些服务？",
        intent="definition",
        platform="deepseek",
        surface="web",
        industry="education",
        article_type="markdown",
        policy_version="fixture-v1",
        as_of=datetime.now(UTC),
        remaining=Budget(edits=10000, added=10000, cost=0, steps=2),
        assessment=Assessment(proxy=(("query_match", 0.0),)),
    )


def _analyze(state, ir):
    present = any((b.original_text or "").startswith("**摘要：**") for b in ir.blocks)
    return Assessment(
        proxy=(("query_match", float(present)),),
        feature_values=(
            Feature(
                name="has_structured_summary",
                value=present,
                available=True,
                version="shadow-wp08-ir-3",
                observed_at=state.as_of,
            ),
        ),
    )


def _run(root, offers, method=Method.BEAM):
    return run(
        root,
        Ports(offers.offers, _analyze, offers.verify),
        Objective("fixture-v1", (("query_match", 1.0),)),
        method,
    )


def test_shadow_formal_receipt_replay_and_parallel_idempotent_storage(wp04, actor):
    source = SOURCE.read_text(encoding="utf8").strip()
    project, headers, article = setup(wp04, actor, "shadow-replay", source)
    report, _ = decision(wp04, "shadow-replay", project, headers, article)
    artifact = execute(wp04, "shadow-replay", report, headers)
    root = root_for(project, wp04.tenants[0], article, source)
    candidate = receipt_candidate(report, artifact["receipt"])
    with scoped(wp04, root.tenant_id, root.project_id) as db:
        retained = shadow_planning.checked_candidate(db, root, candidate)
        assert retained
        assert (
            shadow_planning.checked_candidate(
                db,
                root.model_copy(update={"as_of": root.as_of.replace(year=2020)}),
                candidate,
            )
            is None
        )
        assert shadow_planning.checked_candidate(db, root, uuid4()) is None
    adapter = DecisionOffers(report, retained)
    inventory = adapter.offers(root, parse_state(root, source))
    assert len(inventory) == 63 and len({a.strategy for a in inventory}) == 18
    assert [a.operation for a in inventory if a.kind == Kind.VERIFIED_REPLAY] == [
        "OP_02B"
    ]
    result = _run(root, adapter)
    assert result.action_path == ("OP_02B",)
    child = next(s for s in result.history if s.fingerprint == result.best)
    assert child.content == artifact["diff"]["after"]
    assert child.current_version == candidate
    assert len([f for f in result.feedback if f.verified]) == 1

    request_id = uuid4()

    def save():
        with scoped(wp04, root.tenant_id, root.project_id) as db:
            return shadow_planning.store(db, request_id, result)

    with ThreadPoolExecutor(max_workers=2) as pool:
        assert list(pool.map(lambda _: save(), range(2))) == [result, result]
    with scoped(wp04, root.tenant_id, root.project_id) as db:
        assert (
            shadow_planning.replay(db, root.tenant_id, root.project_id, request_id)
            == result
        )
        with pytest.raises(ValueError, match="SHADOW_REQUEST_CONFLICT"):
            shadow_planning.store(db, request_id, _run(root, adapter, Method.NO_OP))
    with scoped(wp04, wp04.tenants[1], root.project_id) as db:
        assert (
            shadow_planning.replay(db, root.tenant_id, root.project_id, request_id)
            is None
        )
        assert shadow_planning.checked_candidate(db, root, candidate) is None
    with scoped(wp04, root.tenant_id, uuid4()) as db:
        assert (
            shadow_planning.replay(db, root.tenant_id, root.project_id, request_id)
            is None
        )
        assert shadow_planning.checked_candidate(db, root, candidate) is None
    rollback_id = uuid4()
    with pytest.raises(RuntimeError, match="abort"), scoped(
        wp04, root.tenant_id, root.project_id
    ) as db:
        shadow_planning.store(db, rollback_id, result)
        raise RuntimeError("abort")
    with scoped(wp04, root.tenant_id, root.project_id) as db:
        assert (
            shadow_planning.replay(db, root.tenant_id, root.project_id, rollback_id)
            is None
        )
        assert (
            db.scalar(text("SELECT count(*) FROM geo_core.shadow_planning_runs")) == 1
        )
        with pytest.raises(DBAPIError):
            db.execute(text("DELETE FROM geo_core.shadow_planning_runs"))

    if target := os.getenv("GEO_PLAN_REAL_FIXTURE"):
        Path(target).write_text(
            json.dumps(
                artifact
                | {
                    "shadow": result.model_dump(mode="json"),
                    "decision": report,
                    "synthetic": True,
                },
                ensure_ascii=False,
                indent=2,
            ),
            encoding="utf-8",
        )
