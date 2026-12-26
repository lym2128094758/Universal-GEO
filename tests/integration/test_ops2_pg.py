"""Exercise article planning and decision storage in a disposable Studio database."""

import json
import os
from datetime import date
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from geo.studio.api import studio
from geo.studio.store import Store
from scripts.ops2_acceptance import OPS, execute, fingerprint, specimen

CASES = [
    "01A",
    "01B",
    "04B",
    "04D",
    "05C",
    "06A",
    "07A",
    "07B",
    "07C",
    "08A",
    "08B",
    "09A",
    "09B",
    "11A",
]


def grant(fact):
    quote = fact["subject"] + fact["value"]
    return {
        "id": fact["fact_id"],
        "source": fact["source_id"],
        "subject": fact["subject"],
        "attribute": fact["kind"],
        "value": fact["value"],
        "version": "fixture-v1",
        "grade": "A",
        "source_text": quote,
        "quote": quote,
        "span": [0, len(quote)],
        "start": "2020-01-01",
        "end": "2099-01-01",
        "recorded": date.today().isoformat(),
        "authorized": True,
        "reviewed": True,
    }


def test_frozen_project_choices_against_real_plans_and_saved_feedback(db):
    command.upgrade(Config("alembic.ini"), "head")
    store = Store(db)
    capture = []
    with TestClient(studio(db, workers=0), base_url="http://127.0.0.1") as client:

        def post(endpoint, body, status=200):
            response = client.post("/api/" + endpoint, json=body)
            assert response.status_code == status, (
                endpoint,
                body.get("space"),
                response.text[:300],
            )
            return response.json()

        for code in CASES:
            op = "OP_" + code
            space = "probe-" + op
            p = specimen(op)
            post("projects", {"name": space})
            source = {
                "text": p["text"],
                "query": p["query"],
                "format": "markdown",
                "name": "访客指南",
                "frozen": [],
            }
            article = {
                "space": space,
                "name": source["name"],
                "kind": "article",
                "body": source,
            }
            assert post("save", article) == 1
            params = {
                "space": space,
                "name": source["name"],
                "revision": 1,
                "queries": [p["query"]],
                "strategies": [OPS[op]["parent_strategy_id"]],
                "algorithm": "ROLLING_H2",
                "mode": "单策略实验",
                "budget": 1,
            }
            facts = p.get("facts", [])
            if facts:
                no_permission = post("flow/plan", params)
                assert all(a["operation"] != op for a in no_permission["actions"])
                assert len(facts) == 1
                fixture = grant(facts[0])
                knowledge = {
                    "space": space,
                    "kind": "knowledge",
                    "name": fixture["id"],
                    "body": fixture,
                }
                assert post("save", knowledge) == 1
                if op in {"OP_08A", "OP_08B"}:
                    # A bibliography fragment does not authorize attribution of a claim.
                    fragment_only = post("flow/plan", params)
                    assert all(a["operation"] != op for a in fragment_only["actions"])
                    quote = p["target"] + "（来源：" + fixture["value"] + "）"
                    fixture = fixture | {
                        "quote": quote,
                        "source_text": quote,
                        "span": [0, len(quote)],
                    }
                    knowledge = knowledge | {"body": fixture, "base": 1}
                    assert post("save", knowledge) == 2
            plan = post("flow/plan", params)
            matches = [a for a in plan["actions"] if a["operation"] == op]
            assert matches, (op, plan["excluded"])
            pick = matches[0]
            request = {
                "space": space,
                "plan": plan["execution_id"],
                "only": pick["id"],
                "approve": True,
            }
            post("flow/run", request | {"space": "研究草稿"}, 403)
            post("flow/run", request | {"approve": False}, 403)
            post("flow/run", request | {"only": "unapproved"}, 403)
            report = post("flow/run", request)
            rows = report["rounds"] + report["rejected"]
            assert len(rows) == 1 and rows[0]["operation"] == op
            assert rows[0]["text"] == execute(op, p)["text"] != p["text"]
            assert (
                report["counts"]["model_calls"] == 0 and report["publication"] is False
            )
            assert report["experiment_id"] == plan["execution_id"]
            assert len(report["query_ids"]) == 1 and len(report["features"]) == 20
            execution = report["execution_id"]
            saved = store.read(space, "flow_run", execution)[0]["body"]
            assert (
                saved["article_id"] == report["article_id"]
                and saved["version_id"] == report["version_id"]
            )
            decision = {
                "space": space,
                "execution_id": execution,
                "action": "accept",
                "round": 0,
                "feedback": "合成样稿联调",
            }
            post("flow/feedback", decision, 403)
            retain = bool(report["best"])
            chosen = decision | {
                "action": "accept" if retain else "reject",
                "round": report["best"],
            }
            response = post("flow/feedback", chosen)
            assert response["actual"] is None and response["propensity"] is None
            post("flow/feedback", chosen, 409)
            if facts:
                # A new authorization snapshot cannot revive the prior approved plan.
                current = post(
                    "flow/plan", params | {"revision": response["result_revision"]}
                )
                grant_revision = knowledge.get("base", 0) + 1
                revoked = knowledge | {
                    "body": fixture | {"revoked": True},
                    "base": grant_revision,
                }
                assert post("save", revoked) == grant_revision + 1
                post(
                    "flow/run",
                    {"space": space, "plan": current["execution_id"], "approve": True},
                    409,
                )
            versions = store.read(space, "article", source["name"], True)
            assert len(versions) == 1 + int(retain)
            assert versions[-1]["body"]["text"] == source["text"]
            assert versions[0]["body"]["text"] == report["text"]
            assert len(store.read(space, "flow_feedback")) == 1
            capture.append(
                {
                    "operation": op,
                    "plans": len(store.read(space, "flow_plan")),
                    "runs": len(store.read(space, "flow_run")),
                    "feedback": len(store.read(space, "flow_feedback")),
                    "article_versions": len(versions),
                    "grant_versions": len(store.read(space, "knowledge", history=True)),
                    "decision": response["action"],
                    "verdict": rows[0]["verdict"],
                    "source": fingerprint(p["text"]),
                    "candidate": fingerprint(rows[0]["text"]),
                    "stored": fingerprint(versions[0]["body"]["text"]),
                    "revoke_http": 409 if facts else None,
                    "cross_project_http": 403,
                    "duplicate_http": 409,
                    "publication": False,
                    "new_calls": 0,
                }
            )
        assert not store.read("研究草稿", "flow_run") and len(capture) == 14
    directory = os.environ.get("GEO_OPS2_REPORT")
    if directory:
        (Path(directory) / "pg14.json").write_text(
            json.dumps(capture, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
