from pathlib import Path

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from geo.studio.api import studio
from geo.studio.article import unpack
from geo.studio.flow import export
from geo.studio.store import Store


def test_plan_snapshot_review_feedback_and_scoped_approval(db):
    command.upgrade(Config("alembic.ini"), "head")
    store = Store(db)
    s = "研究草稿"
    name = "联查"
    body = Path("configs/studio_flow_sample.md").read_text(encoding="utf8").strip()
    doc = {
        "name": name,
        "format": "markdown",
        "frozen": [],
        "text": body,
        "query": "自习室预约",
    }
    with TestClient(studio(db, workers=0), base_url="http://127.0.0.1") as c:
        store.save(s, "article", name, doc)

        def post(path, **p):
            result = c.post("/api/" + path, json={"space": s, **p})
            assert result.status_code == 200, result.text
            return result.json()

        inp = {
            "name": name,
            "revision": 1,
            "queries": ["自习室预约", "资料阅览"],
            "strategies": [],
            "algorithm": "AUTO",
            "budget": 7,
            "mode": "多轮动态优化",
        }
        p = post("flow/plan", **inp)
        assert len(p["actions"]) >= 4
        run = post("flow/run", plan=p["execution_id"], approve=True)
        assert len(run["rounds"]) == 5 and len(run["rejected"]) == 2
        assert (
            run["counts"]["model_calls"] == 0
            and len({a["version_id"] for a in run["rounds"]}) == 5
        )
        second_window = {**doc, "revision": 1, "queries": [doc["query"], "临时查询"]}
        payload = {
            "space": s,
            "execution_id": run["execution_id"],
            "round": 2,
            "action": "accept",
        }
        assert post("flow/draft", base=0, **second_window) == 1
        conflict = c.post("/api/flow/feedback", json=payload)
        assert conflict.status_code == 409
        assert "草稿" in conflict.json()["detail"]
        assert len(store.read(s, "article", name, history=True)) == 1
        assert not store.read(s, "flow_feedback", run["execution_id"])
        assert (
            store.read(s, "draft", name)[0]["body"]["queries"]
            == second_window["queries"]
        )

        post("flow/draft", base=1, **(second_window | {"queries": [doc["query"]]}))
        discarded = post("flow/run", plan=p["execution_id"], approve=True)
        rejected = post(
            "flow/feedback",
            execution_id=discarded["execution_id"],
            round=0,
            action="reject",
        )
        detail = c.get(
            "/api/flow/run",
            params={
                "space": s,
                "name": name,
                "execution_id": discarded["execution_id"],
            },
        )
        assert detail.status_code == 200
        assert detail.json().get("review") == {
            k: rejected[k]
            for k in ("action", "round", "result_revision", "feedback_time")
        }
        f = post(
            "flow/feedback", execution_id=run["execution_id"], round=2, action="accept"
        )
        assert (
            f["result_revision"] == 2
            and not f["authorized"]
            and f["propensity"] is None
        )
        assert (
            store.read(s, "article", name)[0]["body"]["text"]
            == run["rounds"][1]["text"]
        )
        assert c.post("/api/flow/plan", json={"space": s, **inp}).status_code == 409
        data = {
            "name": name,
            "revision": 2,
            "title": "结构校准",
            "parent": "STR_CORE_0011",
            "query": "开放",
            "rule": {
                "op": "AND",
                "children": [
                    {"op": "BETWEEN", "field": "ctx.char_count", "value": [30, 9000]},
                    {
                        "op": "NOT",
                        "child": {
                            "op": "EQ",
                            "field": "ctx.high_traffic",
                            "value": True,
                        },
                    },
                ],
            },
        }
        assert post("research2/dsl", **data, save=True, base=0)["result"] == "UNKNOWN"
        for plate in ["A", "B"]:
            post(
                "research2/scope",
                action="create",
                strategy=data["parent"],
                fields={
                    "platform": plate,
                    "product": "v1",
                    "industry": "公共",
                    "article_type": "指南",
                    "intent": "咨询",
                    "model": "本地",
                    "start": "2020-01-01",
                    "end": "2099-01-01",
                },
            )
        a, b = store.read(s, "scope2")
        post(
            "research2/scope",
            action="scan",
            key=a["name"],
            base=1,
            signals={"fact_risk": True},
        )
        assert store.read(s, "scope2", a["name"])[0]["body"]["profile"]["paused"]
        assert not store.read(s, "scope2", b["name"])[0]["body"]["profile"]["paused"]
        assert not post(
            "flow/plan",
            **{
                **inp,
                "revision": 2,
                "scope": a["name"],
                "strategies": [data["parent"]],
            },
        )["actions"]
        assert post(
            "flow/plan",
            **{
                **inp,
                "revision": 2,
                "scope": b["name"],
                "strategies": [data["parent"]],
            },
        )["actions"]
        assert unpack(export(doc, "docx"), "docx")[0][0] == body.splitlines()[0]
        assert b"&lt;script" in export({**doc, "text": "<script>"}, "html")
