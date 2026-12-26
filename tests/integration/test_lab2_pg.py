import json
import os
from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text
from test_exclusive076_pg import FACT, METRIC, OWNER, TARGET
from test_recall17_pg import TAIL, grant
from test_scope_operations068_pg import EXTRA

from geo.studio.lab2 import dispatch2, install
from geo.studio.service import DEMO, seed
from geo.studio.store import Store


def test_study_postgres_real_article_and_shadow_review(db):
    command.upgrade(Config("alembic.ini"), "head")
    store = Store(db)
    seed(store)
    # A safe heading adjustment with zero measured gain is retained as a candidate.
    source = {**DEMO, "text": DEMO["text"].replace("## 开放", "##### 开放")}
    store.save("离线示例", "article", DEMO["name"], source, 1)
    app = FastAPI()
    install(app, store)
    space = "离线示例"
    with TestClient(app) as client:

        def post(endpoint, **params):
            response = client.post(
                "/api/lab2/" + endpoint, json={"space": space, **params}
            )
            assert response.status_code == 200, response.text
            return response.json()

        def run(job):
            assert store.run_one(lambda rec, pulse: dispatch2(store, rec, pulse))
            return store.rows("select * from geo_studio.jobs where id=:n", n=job)[0]

        cfg = {
            "dataset": "project",
            "families": [DEMO["name"]],
            "primary": "tokens",
            "design": "算法对照",
            "authorized": True,
            "preregister": True,
            "queries": [DEMO["query"]],
        }
        job = post("run", config=cfg)
        row = run(job)
        assert row["status"] == "done", row["error"]
        assert len(row["result"]["rows"]) == 2
        assert len(store.read(space, "flow_run")) == 2
        assert all(
            r["execution_id"]
            and r["safe_checkpoints"] > 0
            and r["selected_checkpoint"] == 0
            and r["flow_verdict"] == "NO_OP"
            and not r["actual_text_changed"]
            and r["local_evaluation"]["score"] == 0
            for r in row["result"]["rows"]
        )
        assert len(store.read(space, "article", history=True)) == 2
        assert not store.read("研究草稿", "flow_run")
        job = post("run", config=cfg)
        store.save(space, "article", DEMO["name"], DEMO, 2)
        assert run(job)["status"] == "failed"
        negative = run(post("run", config=cfg))
        assert all(
            not r["actual_text_changed"] and r["safe_checkpoints"] == 0
            for r in negative["result"]["rows"]
        )
        fact = grant(("tier_AB_unique_fact", OWNER, FACT, FACT)) | {"exclusive": True}
        text_with_gap = "# 馆藏查阅手册\n\n" + TARGET + TAIL + EXTRA
        cust = DEMO | {"text": text_with_gap, "query": METRIC + "多少？"}
        store.save(space, "article", DEMO["name"], cust, 3)
        store.save(space, "knowledge", fact["id"], fact)
        controls = cfg | {
            "queries": [cust["query"]],
            "strategies": ["STR_CORE_0013"],
            "alternative": "DOCUMENT_H2",
        }
        positive = run(post("run", config=controls))
        assert positive["status"] == "done", positive["error"]
        assert all(
            r["actual_text_changed"]
            and r["selected_checkpoint"] == 1
            and r["verification"]["status"] == "PASS"
            and r["safe_rate"] == 1
            and r["local_evaluation"]["score"] > 0
            for r in positive["result"]["rows"]
        )
        assert (
            store.read(space, "article", DEMO["name"])[0]["body"]["text"]
            == text_with_gap
        )
        audit = post("audit", job=str(positive["id"]))
        assert not audit["design_errors"] and audit["status"] in ("MATCH", "PARTIAL")
        revoked_job = post("run", config=controls)
        store.save(space, "knowledge", fact["id"], fact | {"revoked": True}, 1)
        assert run(revoked_job)["status"] == "failed"
        if evidence_file := os.getenv("GEO_LAB072_EVIDENCE"):
            rows = {
                "zero_gain": row["result"]["rows"],
                "no_candidate": negative["result"]["rows"],
                "positive": positive["result"]["rows"],
            }
            fields = (
                "arm",
                "execution_id",
                "selected_checkpoint",
                "safe_checkpoints",
                "flow_verdict",
                "actual_text_changed",
                "local_evaluation",
                "safe_rate",
            )
            summary = {
                case: [{key: entry[key] for key in fields} for entry in arms]
                for case, arms in rows.items()
            }
            summary.update(audit=audit["status"], retracted="failed")
            Path(evidence_file).write_text(
                json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8"
            )
        store.save(
            space,
            "flow_feedback",
            "e",
            {
                "execution_id": "e",
                "authorized": False,
                "actual": None,
                "propensity": None,
                "verdict": "REVIEW_REQUIRED",
            },
        )
        first = post("train", seed=42)
        model = run(first)
        assert model["result"]["business_training_rows"] == 0
        assert model["result"]["screen"]["OUTCOME"] == 1
        assert model["result"]["quarantine"][0]["checks"]["passed"]
        assert len(model["result"]["shadow"]["predictions"]) == 48
        second = post("train", seed=43)
        run(second)
        for i, (job, mode) in enumerate(
            ((first, "shadow"), (second, "shadow"), (first, "rollback"))
        ):
            assert (
                post(
                    "review",
                    action=mode,
                    job=job,
                    actor="fixture",
                    reason="合成研究",
                    base=i,
                )
                == i + 1
            )
        assert (
            post(
                "review",
                action="candidate_approve",
                job=first,
                actor="fixture",
                reason="合成测试",
                base=0,
            )
            == 1
        )
        assert not store.read(space, "lab2_review", first)[0]["body"]["enabled"]
        assert store.read(space, "lab2_review", "shadow")[0]["body"]["job"] == first
        assert not store.read("研究草稿", "lab2_review")
        with db.connect() as conn:
            assert (
                conn.execute(text("SELECT COUNT(*) FROM geo_studio.events")).scalar()
                >= 12
            )
