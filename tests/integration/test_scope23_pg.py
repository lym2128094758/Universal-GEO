"""A scope grant can lapse without changing the A/B facts used in a draft."""

from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient

from geo.studio import flow
from geo.studio.api import studio
from geo.studio.store import Store

SPACE = "研究草稿"
NAME = "独立验证"
ARTICLE = Path("configs/studio_flow_sample.md").read_text(encoding="utf8").strip()


def source(name, grade, value="16元"):
    text = f"{name}的费用为{value}"
    return {
        "source": name,
        "id": "fees",
        "subject": name,
        "attribute": "numeric_spec",
        "recorded": "2022-03-01",
        "start": "2022-03-01",
        "end": "2099-01-01",
        "reviewed": True,
        "authorized": True,
        "grade": grade,
        "version": "v1",
        "value": value,
        "quote": text,
        "span": [0, len(text)],
        "source_text": text,
    }


@pytest.fixture
def scope_case(db):
    command.upgrade(Config("alembic.ini"), "head")
    store = Store(db)
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:

        def post(path, **params):
            return client.post("/api/" + path, json={"space": SPACE, **params})

        def ok(path, **params):
            response = post(path, **params)
            assert response.status_code == 200, response.text[:200]
            return response.json()

        store.save(
            SPACE,
            "article",
            NAME,
            {
                "name": NAME,
                "text": ARTICLE,
                "format": "markdown",
                "frozen": [],
                "query": "自习室预约",
            },
        )
        store.save(SPACE, "knowledge", "主来源", source("甲馆", "A"))
        store.save(SPACE, "knowledge", "附加来源", source("乙馆", "C"))
        scopes = []
        for label, bindings in [("联合", ["甲馆", "乙馆"]), ("对照", ["甲馆"])]:
            fields = {
                "platform": label,
                "product": "v1",
                "industry": "公共",
                "article_type": "指南",
                "intent": "咨询",
                "model": "本地",
                "start": "2020-01-01",
                "end": "2099-01-01",
            }
            result = ok(
                "research2/scope",
                action="create",
                strategy="STR_CORE_0011",
                fields=fields,
                sources=bindings,
            )
            scopes.append(result["profile"]["scope"])
        params = {
            "name": NAME,
            "revision": 1,
            "queries": ["自习室预约", "资料阅览"],
            "strategies": [],
            "algorithm": "AUTO",
            "budget": 7,
            "mode": "多轮动态优化",
            "scope": scopes[0],
        }
        facts, _, _ = flow.resources(store, SPACE, scopes[0])
        assert [f["source_id"] for f in facts] == ["甲馆"]
        yield store, post, ok, params, scopes[1]


@pytest.mark.parametrize(
    "reason",
    ["expired", "unreviewed", "unauthorized", "revoked", "conflict", "wrong_scope"],
)
def test_lapsed_source_denies_all_writes_even_if_projection_is_stale(
    scope_case, reason
):
    store, post, ok, params, control = scope_case
    plan = ok("flow/plan", **params)
    confirm = {"plan": plan["execution_id"], "approve": True}
    run = ok("flow/run", **confirm)
    assert run["rounds"][1]["verdict"] == "PASS"
    accept = {"execution_id": run["execution_id"], "round": 2, "action": "accept"}
    # Simulate the interval between a knowledge commit and an asynchronous rescan.
    changes = {
        "expired": {"end": "2023-03-01"},
        "unreviewed": {"reviewed": False},
        "unauthorized": {"authorized": False},
        "revoked": {"revoked": True, "id": "withdrawal"},
        "conflict": {**source("乙馆", "C", "17元"), "source": "另一则公告"},
        "wrong_scope": {"scope": control},
    }
    store.save(
        SPACE,
        "knowledge",
        "变更",
        {**source("乙馆", "C"), **changes[reason], "recorded": "2023-04-01"},
    )
    assert not store.read(SPACE, "scope2", params["scope"])[0]["body"]["profile"][
        "paused"
    ]
    statuses = [
        post(path, **p).status_code
        for path, p in [
            ("flow/plan", params),
            ("flow/run", confirm),
            ("flow/feedback", accept),
        ]
    ]
    assert statuses == [403, 403, 403]
    for kind, count in [
        ("flow_plan", 1),
        ("flow_run", 1),
        ("flow_feedback", 0),
        ("article", 1),
    ]:
        assert len(store.read(SPACE, kind, history=True)) == count
    assert ok("flow/plan", **(params | {"scope": control}))["actions"]
    assert ok("flow/plan", **(params | {"scope": ""}))["actions"]
    rejected = ok("flow/feedback", **(accept | {"action": "reject"}))
    assert rejected["result_revision"] == 1 and not rejected["authorized"]


@pytest.mark.parametrize("phase", ["plan", "run"])
def test_loss_during_simulation_discards_pending_record(scope_case, monkeypatch, phase):
    store, post, ok, params, _ = scope_case
    if phase == "run":
        params = {"plan": ok("flow/plan", **params)["execution_id"], "approve": True}
    simulate = flow.simulate

    def revoke(*args, **kwargs):
        result = simulate(*args, **kwargs)
        store.save(
            SPACE,
            "knowledge",
            "撤权",
            {**source("乙馆", "C"), "recorded": "2024-01-01", "revoked": True},
        )
        return result

    monkeypatch.setattr(flow, "simulate", revoke)
    assert post("flow/" + phase, **params).status_code == 403
    assert not store.read(SPACE, "flow_" + phase)


@pytest.mark.parametrize("phase", ["plan", "run", "experiment"])
def test_unscoped_article_changes_during_simulation(scope_case, monkeypatch, phase):
    store, post, ok, params, _ = scope_case
    params["scope"] = ""
    if phase == "run":
        params = {"plan": ok("flow/plan", **params)["execution_id"], "approve": True}
    simulate = flow.simulate

    def replace(*args, **kwargs):
        result = simulate(*args, **kwargs)
        doc = store.read(SPACE, "article", NAME)[0]["body"]
        store.save(
            SPACE, "article", NAME, {**doc, "text": doc["text"] + "\n修订后的材料。"}, 1
        )
        return result

    monkeypatch.setattr(flow, "simulate", replace)
    if phase == "experiment":
        with pytest.raises(flow.Conflict):
            flow.run_article(store, SPACE, NAME, 1, params["queries"], [], "AUTO", 2)
    else:
        assert post("flow/" + phase, **params).status_code == 409
    assert not store.read(SPACE, "flow_plan" if phase == "plan" else "flow_run")
    assert store.read(SPACE, "article", NAME)[0]["revision"] == 2
