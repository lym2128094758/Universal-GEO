"""Exercise current R4A-R1 without serving the held-out candidate split."""

import json
import os
from pathlib import Path

from test_article_diagnosis import _import
from test_wp11_plans import actor, build
from test_wp12_generation import enabled

from geo.benchmark.corpus import corpus

_ = actor


def test_infra_benchmark_baseline(wp04, actor):
    manifest, articles = corpus()
    export = os.getenv("GEO_INFRA_A_OUTPUT")
    runnable = [entry for entry in articles if entry["split"] != "sealed_candidate"]
    if export is None:
        runnable = runnable[:1]
    project = wp04.project()
    headers = actor(project)
    enabled(wp04, project)
    wp04.client.app.state.wp12_semantic_mock_projects = (
        wp04.client.app.state.wp12_isolated_projects
    )
    collected = []
    for row in runnable:
        key = row["article_id"]
        article = _import(wp04, project, key, row["original"])
        scope = {
            "project_id": project["project_id"],
            "article_version_id": article["version_id"],
        }
        response = wp04.client.post(
            f"/articles/{article['source_article_id']}/diagnose",
            json=scope | {"diagnosis_config": {"parser_version": "wp08-ir-3"}},
            headers=headers(key + "-diagnose"),
        )
        assert response.status_code == 200, response.json()
        snap = response.json()
        for query in row["queries"]:
            response = wp04.client.post(
                "/optimization-runs",
                headers=headers(query["query_id"]),
                json=scope
                | {
                    "feature_snapshot_id": snap["diagnosis_id"],
                    "optimization_mode": "SOURCE_SEMANTIC",
                    "query_intent": query["intent"],
                    "semantic_query": query["question"],
                },
            )
            assert response.status_code == 202, response.json()
            response = wp04.client.get(
                f"/optimization-runs/{response.json()['run_id']}",
                headers=wp04.headers(),
            )
            decision = response.json()
            assert "solver_status" in decision, decision
            result = build(wp04, decision, query["query_id"] + "-plan")
            plan = result.json()
            assert result.status_code in (200, 201), plan
            assert len(decision["candidate_strategy_pool"]) == 18
            collected.append(
                {
                    "article_id": key,
                    "query_id": query["query_id"],
                    "query_label": query["label"],
                    "intent_source": "OFFLINE_CALLER_INTENT",
                    "split": row["split"],
                    "features": {
                        k: f["status"] for k, f in decision["features"].items()
                    },
                    "action": decision["action"],
                    "missing": decision["missing_fact_requests"],
                    "selected": decision["selected_strategies"],
                    "unselected": decision["unselected_strategies"],
                    "solver": decision["solver_status"],
                    "candidates": [
                        {
                            "id": c["strategy_id"],
                            "diagnostics": c.get("semantic_diagnostics"),
                            "policy": c.get("policy_reasons", []),
                        }
                        for c in decision["candidate_strategy_pool"]
                    ],
                    "slots": len(plan["slots"]),
                    "generation": "NOT_RUN",
                    "verification": "NOT_RUN",
                    "restoration": "NOT_RUN",
                }
            )
    assert len(collected) == len(runnable) * 5
    if export:
        output = Path(export)
        output.mkdir(parents=True, exist_ok=True)
        (output / "baseline.jsonl").write_text(
            "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in collected),
            encoding="utf-8",
        )
        (output / "manifest.json").write_text(
            json.dumps(manifest, ensure_ascii=False), encoding="utf-8"
        )
