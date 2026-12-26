"""Exercise local reward selection using the same article and plan in PostgreSQL."""

import json
import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from geo.studio.api import studio
from geo.studio.store import Store


def test_tied_rounds_keep_original_and_persist_observation(db):
    command.upgrade(Config("alembic.ini"), "head")
    name, space = "有版本的查询", "研究草稿"
    source = Path("configs/studio_flow_sample.md").read_text(encoding="utf8").strip()
    shop = Store(db)
    shop.save(
        space,
        "article",
        name,
        {
            "name": name,
            "text": source,
            "format": "markdown",
            "frozen": [],
            "query": "自习室预约",
        },
    )
    with TestClient(studio(db, workers=0), base_url="http://127.0.0.1") as client:

        def post(path, **body):
            response = client.post("/api/flow/" + path, json={"space": space, **body})
            assert response.status_code == 200
            return response.json()

        plan = post(
            "plan",
            name=name,
            revision=1,
            queries=["自习室预约", "资料阅览", "热带雨林植物"],
            strategies=[],
            algorithm="AUTO",
            budget=7,
            mode="多轮动态优化",
        )
        run = post("run", plan=plan["execution_id"], approve=True)
        wanted = os.getenv("GEO_REWARD067_EVIDENCE")
        if wanted:
            doc = {
                "rounds": len(run["rounds"]),
                "selected_round": run["best"],
                "selected_gain": run["local_gain"],
                "steps": [
                    {
                        "old": r["reward"]["local_gain"],
                        "new": r.get("evaluation"),
                        "gate": r["verdict"],
                    }
                    for r in run["rounds"]
                ],
                "no_op": run.get("evaluation"),
                "plan_prediction": plan.get("prediction"),
            }
            Path(wanted).write_text(
                json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf8"
            )
        assert len(run["rounds"]) == 5
        assert all(r["reward"]["local_gain"] == 0 for r in run["rounds"])
        assert run["best"] == 0
        assert run["text"] == source and run["local_gain"] == 0
        assert run["evaluation"]["status"] == "NO_OP"
        assert run["evaluation"]["actual_cost"] is None
        assert all(r["evaluation"]["score"] == 0 for r in run["rounds"])
        assert all(
            r["evaluation"]["queries"][2]["coverage"] is None for r in run["rounds"]
        )
        assert plan["prediction"]["currency_cost"] is None
        saved = shop.read(space, "flow_run", run["execution_id"])[0]["body"]
        assert saved["evaluation"] == run["evaluation"]
        reopened = client.get(
            "/api/flow/run",
            params={"space": space, "name": name, "execution_id": run["execution_id"]},
        )
        assert (
            reopened.status_code == 200
            and reopened.json()["evaluation"] == saved["evaluation"]
        )
