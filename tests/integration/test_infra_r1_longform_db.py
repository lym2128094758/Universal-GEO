import json
import os
from pathlib import Path
from uuid import UUID

from test_article_diagnosis import _import
from test_r4a_semantic import decide
from test_wp11_plans import actor, build
from test_wp12_generation import enabled

from geo.benchmark.longform import dataset
from geo.document_processing.ir import parse_document

_ = actor


def test_longform_decision_matrix(wp04, actor):
    _, corpus = dataset()
    export = os.getenv("GEO_INFRA_R1_BENCH")
    project = wp04.project()
    enabled(wp04, project)
    headers = actor(project)
    state = wp04.client.app.state
    state.wp12_semantic_mock_projects = state.wp12_isolated_projects
    reports = []
    for entry in corpus if export else corpus[:1]:
        key = entry["article_id"]
        article = _import(wp04, project, key, entry["article"])
        scope = {
            "project_id": project["project_id"],
            "article_version_id": article["version_id"],
        }
        config = {"parser_version": "wp08-ir-3"}
        if entry["situation"] == "保持原文":
            ir = parse_document(
                entry["article"].encode(),
                "markdown",
                version_id=UUID(article["version_id"]),
                tenant_id=wp04.tenants[0],
                source_uri="fixture:infra-r1",
                parser_version="wp08-ir-3",
            )
            candidates = sorted(
                (
                    b
                    for b in ir.blocks
                    if b.content_sha256 and b.source_byte_start is not None
                ),
                key=lambda b: (b.source_byte_start, -b.source_byte_end),
            )
            disjoint = []
            end = -1
            for block in candidates:
                if block.source_byte_start >= end:
                    disjoint.append(
                        {
                            "block_index": block.block_index,
                            "original_sha256": block.content_sha256,
                            "reason": "fixture full protection",
                        }
                    )
                    end = block.source_byte_end
            config["freezes"] = disjoint
        response = wp04.client.post(
            f"/articles/{article['source_article_id']}/diagnose",
            json=scope | {"diagnosis_config": config},
            headers=wp04.headers(key + "-diagnose"),
        )
        assert response.status_code == 200, response.json()
        request = scope | {
            "feature_snapshot_id": response.json()["diagnosis_id"],
            "optimization_mode": "SOURCE_SEMANTIC",
        }
        for i, q in enumerate(entry["queries"]):
            run_key = f"{key}-{i}"
            report = decide(wp04, headers, request, run_key, q["text"], q["intent"])
            plan = build(wp04, report, run_key + "-plan")
            assert plan.status_code in (200, 201), plan.json()
            reports.append(
                {
                    "article_id": key,
                    "query": i,
                    "tier": entry["tier"],
                    "situation": entry["situation"],
                    "action": report["action"],
                    "selected": report["selected_strategies"],
                    "solver": report["solver_status"],
                    "expected_label": q["expected"],
                    "missing_fact_requests": report["missing_fact_requests"],
                    "slots": len(plan.json()["slots"]),
                    "candidates": [
                        {
                            "id": c["strategy_id"],
                            "diagnostics": c.get("semantic_diagnostics"),
                            "policy": c["policy_reasons"],
                            "frozen_result": c.get("frozen_profile_result"),
                        }
                        for c in report["candidate_strategy_pool"]
                    ],
                    "rejections": report["rejection_reasons"],
                }
            )
    if export:
        Path(export).write_text(
            "".join(json.dumps(r, ensure_ascii=False) + "\n" for r in reports),
            encoding="utf-8",
        )
