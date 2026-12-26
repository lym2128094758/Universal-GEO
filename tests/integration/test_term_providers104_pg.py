"""Exercise a real multi-round path with mandatory and replaceable evidence."""

import json
import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from test_document_horizons096_pg import QUERIES, SOURCE, TERMS
from test_recall17_pg import ALIAS, GLOSS, grant

from geo.studio.api import studio


def test_document_paths_require_heading_and_one_equivalent_term_provider(db):
    command.upgrade(Config("alembic.ini"), "head")
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:
        space, name = "term-providers104", "档案指南"

        def post(path, body, expected=200):
            response = client.post("/api/" + path, json=body)
            assert response.status_code == expected, (path, response.text[:300])
            return response.json()

        def knowledge(row):
            return {"space": space, "kind": "knowledge", "name": row["id"], "body": row}

        def planned(**kw):
            return post(
                "flow/plan",
                {
                    "space": space,
                    "name": name,
                    "revision": 1,
                    "queries": QUERIES,
                    "strategies": ["STR_CORE_0009", "STR_CORE_0015"],
                    "algorithm": "DOCUMENT_H5",
                    "budget": 5,
                    "mode": "多轮动态优化",
                    "runtime_ms": 8000,
                    "node_budget": 80,
                    "edit_budget": 150,
                }
                | kw,
            )

        def run(plan, status=200):
            return post(
                "flow/run",
                {
                    "space": space,
                    "plan": plan["execution_id"],
                    "approve": True,
                },
                status,
            )

        post("projects", {"name": space})
        assert (
            post(
                "save",
                {
                    "space": space,
                    "name": name,
                    "kind": "article",
                    "body": {
                        "name": name,
                        "format": "markdown",
                        "text": SOURCE,
                        "frozen": [],
                    },
                },
            )
            == 1
        )
        primary, secondary = [], []
        for term, value in TERMS:
            quote = f"南坪书房：术语{term}的上位概念为{value}。"
            fact = grant((GLOSS, term, value, quote))
            primary.append(fact | {"id": fact["id"] + "甲", "source": "甲来源" + term})
            secondary.append(
                fact
                | {"id": fact["id"] + "乙", "source": "乙来源" + term, "grade": "B"}
            )
        for fact in primary + secondary:
            assert post("save", knowledge(fact)) == 1
        assert not planned()["actions"]
        assert post("save", knowledge(grant(ALIAS))) == 1

        basis = planned()
        assert [a["operation"] for a in basis["actions"]] == ["OP_09A"]
        first = run(basis)
        assert first["best"] == 5
        assert [r["operation"] for r in first["rounds"]] == ["OP_09A"] + ["OP_15E"] * 4
        heading_id = first["rounds"][0]["fact_ids"][0]
        for round_ in first["rounds"][1:]:
            assert len(round_["fact_ids"]) == 2
            assert round_["fact_ids"][1] == heading_id
            assert len(round_["alternate_fact_ids"]) == 1
            assert round_["alternate_fact_ids"][0] != round_["fact_ids"][0]
        lower_budget = run(planned(budget=3))
        assert 0 < lower_budget["best"] <= 3
        assert len(lower_budget["rounds"]) <= 3

        comparisons = [("DOCUMENT_H5", first)]
        for method in ("GREEDY", "ROLLING_H2", "DOCUMENT_H3"):
            comparisons.append((method, run(planned(algorithm=method))))
        pending = planned()
        for fact in primary:
            assert post("save", knowledge(fact | {"revoked": True}) | {"base": 1}) == 2
        run(pending, 409)
        recovered_plan = planned()
        recovered = run(recovered_plan)
        assert recovered["best"] == 5
        assert recovered["text"] == first["text"]
        assert recovered["evaluation"]["score"] == first["evaluation"]["score"]
        original = {r["text"]: r for r in first["rounds"][1:]}
        for row in recovered["rounds"][1:]:
            prior = original[row["text"]]
            assert row["fact_ids"] == [prior["alternate_fact_ids"][0], heading_id]
            assert "alternate_fact_ids" not in row
        assert all(
            result["evaluation"]["scope_id"] == first["evaluation"]["scope_id"]
            for _, result in comparisons
        )
        for _, report in comparisons + [
            ("THREE_STEP", lower_budget),
            ("RECOVERED", recovered),
        ]:
            assert report["counts"]["simulated_nodes"] <= 80
            assert all(row["verdict"] == "PASS" for row in report["rounds"])
            assert report["publication"] is False

        term, value = TERMS[0]
        contradictory = grant(
            (GLOSS, term, value, f"南坪书房：术语{term}的下位概念为{value}。")
        )
        contradictory = contradictory | {
            "id": contradictory["id"] + "冲突",
            "source": "冲突说明",
        }
        assert post("save", knowledge(contradictory)) == 1
        conflicted = run(planned())
        assert len(conflicted["rounds"]) <= 4
        assert all(
            quote["quote"] not in conflicted["text"]
            for quote in (primary[0], contradictory)
        )

        if output := os.getenv("GEO_BUILD104_REPORT"):
            report = {
                "work_package": "BUILD-104",
                "scope": "ISOLATED_POSTGRESQL_ONE_SYNTHETIC_ARTICLE_FAMILY",
                "constraints": {
                    "steps": 5,
                    "wall_ms": 8000,
                    "nodes": 80,
                    "edit_characters": 150,
                },
                "common_budget": [
                    {
                        "method": method,
                        "verified_steps": len(result["rounds"]),
                        "retained_steps": result["best"],
                        "local_score": result["evaluation"]["score"],
                        "retained_edit_characters": result["evaluation"]["cost"][
                            "kept_path_edit_characters"
                        ],
                        "observed_nodes": result["counts"]["simulated_nodes"],
                    }
                    for method, result in comparisons
                ],
                "required_heading_proof": True,
                "equivalent_providers_per_term": 2,
                "three_step_limit_retained": lower_budget["best"],
                "revoked_plan_status": 409,
                "replanned_with_surviving_provider": recovered["best"],
                "contradictory_relation_emitted": False,
                "platform_effect": None,
            }
            Path(output).write_text(
                json.dumps(report, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
            )
