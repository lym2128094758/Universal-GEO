"""Real PostgreSQL continuation through independently approved plans."""

import json
import os
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from test_geo_exec001_pipeline import ASSET, actor, setup
from test_r3_audience_pipeline import AUDIENCE
from test_shadow_planning import scoped

from geo.application import continuation as lane
from geo.application.content_errors import ContentError
from geo.decision.plan_models import ReviewRequest
from geo.generation.generation_models import GenerateRequest
from geo.infrastructure.storage.config import open_store

_ = actor


def prepare_options(wp04, store, policy, version):
    rows = []
    for profile in lane.PROFILES:
        with scoped(wp04, policy.tenant, policy.project) as db:
            data = lane.prepare(db, store, policy, version, profile)
        rows.append(data)
    return rows


def best_option(rows):
    eligible = [r for r in rows if len(r["plan"]["slots"]) == 1]

    def key(row):
        # Compare the same deterministic score field, with edit cost and NO_OP recorded separately.
        selected = set(row["report"]["selected_strategies"])
        return (
            -sum(
                x["score"]["raw_rank_score"]
                for x in row["report"]["candidate_strategy_pool"]
                if x["strategy_id"] in selected
            ),
            row["plan"]["slots"][0]["budget"]["max_changed_chars"],
            row["plan"]["slots"][0]["operation_id"],
        )

    return min(eligible, key=key, default=None)


def apply(wp04, store, policy, row):
    prepared = row["plan"]
    request = GenerateRequest(
        project_id=policy.project,
        plan_id=UUID(prepared["plan"]["plan_id"]),
        expected_plan_hash=prepared["plan_hash"],
    )
    run = UUID(row["report"]["decision_id"])
    with (
        scoped(wp04, policy.tenant, policy.project) as db,
        pytest.raises(ContentError, match="approval"),
    ):
        lane.execute(db, store, policy, run, request, key="unapproved")
    review = ReviewRequest(
        **request.model_dump(exclude={"external_material_id"}),
        action="APPROVE",
        reason="Isolated synthetic document review",
    )
    with scoped(wp04, policy.tenant, policy.project) as db:
        lane.approve(db, store, policy, run, review, actor="continuation-reviewer")
    with scoped(wp04, policy.tenant, policy.project) as db:
        return lane.execute(db, store, policy, run, request, key=str(uuid4()))


def test_real_continuation_never_opens_public_read(wp04, actor):
    body = (ASSET / "geo_exec001_education.md").read_text(encoding="utf8").strip()
    body += "\n\n### 预约资格\n\n" + AUDIENCE
    project, headers, article = setup(wp04, actor, "continuation-r1", body)
    tenant, project_id = wp04.tenants[0], UUID(project["project_id"])
    original = UUID(article["version_id"])
    store = open_store(tenant)
    policy = lane.Policy(
        tenant,
        project_id,
        original,
        "continuation-operator",
        frozenset({"continuation-reviewer"}),
    )
    records = []
    version = original
    for i in range(3):
        rows = prepare_options(wp04, store, policy, version)
        choice = best_option(rows)
        if choice is None:
            records.append({"options": rows, "stop": "NO_OP"})
            break
        result = apply(wp04, store, policy, choice)
        version = UUID(result["receipt"]["candidate_version_id"])
        records.append({"options": rows, "result": result})
        assert result["round_index"] == i + 1
        assert (
            result["receipt"]["article_version_id"]
            != result["receipt"]["candidate_version_id"]
        )
        opaque = wp04.client.get(
            f"/article-versions/{version}", headers=headers(str(uuid4()))
        )
        assert opaque.status_code == 403
        ordinary = wp04.client.post(
            f"/articles/{article['source_article_id']}/diagnose",
            headers=headers(str(uuid4())) | {"X-GEO-Continuation": "true"},
            json={"project_id": str(project_id), "article_version_id": str(version)},
        )
        assert ordinary.status_code == 403
        if not result["can_continue"]:
            break
    if output := os.getenv("GEO_CONTINUATION_OUTPUT"):
        path = Path(output)
        path.mkdir(parents=True, exist_ok=True)
        (path / "retained-chain.json").write_text(
            json.dumps(
                {"original": body, "rounds": records},
                ensure_ascii=False,
                default=str,
                indent=2,
            ),
            encoding="utf8",
        )
    assert sum("result" in x for x in records) >= 2
