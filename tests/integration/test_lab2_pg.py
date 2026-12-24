from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy import text

from geo.studio.lab2 import dispatch2, install
from geo.studio.service import DEMO, seed
from geo.studio.store import Store


def test_study_postgres_real_article_and_shadow_review(db):
    command.upgrade(Config("alembic.ini"), "head")
    store = Store(db)
    seed(store)
    # A skipped heading level is actionable, the unmodified sample is a negative control.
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
            r["execution_id"] and r["actual_text_changed"]
            for r in row["result"]["rows"]
        )
        assert len(store.read(space, "article", history=True)) == 2
        assert not store.read("研究草稿", "flow_run")
        job = post("run", config=cfg)
        store.save(space, "article", DEMO["name"], DEMO, 2)
        assert run(job)["status"] == "failed"
        negative = run(post("run", config=cfg))
        assert all(not r["actual_text_changed"] for r in negative["result"]["rows"])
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
