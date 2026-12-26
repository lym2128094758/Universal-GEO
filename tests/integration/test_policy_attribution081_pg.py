"""Paired policy ablation with actual plans, edits and one source version."""

import json
import os
from pathlib import Path

import pytest
from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from test_recall17_pg import ALIAS, TAIL, grant
from test_scope_operations068_pg import EXTRA, RELATION

from geo.build_learning.methods import attribution, ope
from geo.studio.api import studio
from geo.studio.store import Store


def test_measured_policy_margins_do_not_imply_an_executable_reverse_order(db):
    command.upgrade(Config("alembic.ini"), "head")
    space, name = "研究草稿", "同版前置实验"
    raw = "# 南坪\n\n南坪书房提供预约卡。" + TAIL + EXTRA
    query = "预约卡借阅凭证"
    alias, term = "STR_CORE_0009", "STR_CORE_0015"
    records = {}
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:

        def post(path, payload, status=200):
            response = client.post("/api/" + path, json=payload)
            assert response.status_code == status, (path, response.text[:360])
            return response.json()

        post(
            "save",
            {
                "space": space,
                "kind": "article",
                "name": name,
                "body": {
                    "name": name,
                    "format": "markdown",
                    "text": raw,
                    "query": query,
                    "frozen": [],
                },
            },
        )
        for fact in (ALIAS, RELATION):
            approved = grant(fact)
            post(
                "save",
                {
                    "space": space,
                    "kind": "knowledge",
                    "name": approved["id"],
                    "body": approved,
                },
            )

        for selected in ((alias, term), (), (term,), (alias,)):
            strategies = list(selected) or ["STR_CORE_0018"]
            proposal = post(
                "flow/plan",
                {
                    "space": space,
                    "name": name,
                    "revision": 1,
                    "queries": [query],
                    "strategies": strategies,
                    "mode": "多轮动态优化",
                    "algorithm": "AUTO",
                    "budget": 2,
                },
            )
            request = {
                "plan": proposal["execution_id"],
                "approve": True,
                "space": space,
            }
            run = post("flow/run", request)
            records[frozenset(selected)] = (proposal, request, run)

        both = records[frozenset((alias, term))][2]
        first, second = both["rounds"]
        assert [r["operation"] for r in both["rounds"]] == ["OP_09A", "OP_15E"]
        assert both["best"] == 2 and both["evaluation"]["score"] > 0
        assert first["evaluation"]["score"] == 0
        assert second["before"] == first["text"]
        assert first["fact_ids"][0] in second["fact_ids"]
        assert records[frozenset((term,))][2]["rounds"] == []
        assert not records[frozenset()][0]["actions"]
        proposal, request, _ = records[frozenset((alias, term))]
        assert [a["operation"] for a in proposal["actions"]] == ["OP_09A"]
        post("flow/run", request | {"only": second["id"]}, 403)
        identity = {
            (r["article_id"], r["version_id"], r["stamp"], r["evaluation"]["scope_id"])
            for _, _, r in records.values()
        }
        assert len(identity) == 1
        history = Store(db).read(space, "article", name, history=True)
        assert len(history) == 1 and history[0]["body"]["text"] == raw

    values = {arm: r["evaluation"]["score"] for arm, (_, _, r) in records.items()}
    projected = attribution(values)
    edge = values[frozenset((alias, term))]
    assert projected["shapley"] == {alias: edge / 2, term: edge / 2}
    assert projected["interaction"] == {alias + "×" + term: edge}
    assert not any(r["decision_trace"]["propensity"] for _, _, r in records.values())
    with pytest.raises(ValueError, match="No logged propensity"):
        ope(
            [
                {
                    "mechanism": r["decision_trace"]["mechanism"],
                    "exploration_prob": None,
                }
                for _, _, r in records.values()
            ]
        )
    if output := os.getenv("GEO_POLICY081_EVIDENCE"):
        projected["arms"] = [
            {
                "strategies": sorted(arm),
                "execution_id": r["execution_id"],
                "operations": [step["operation"] for step in r["rounds"]],
                "score": r["evaluation"]["score"],
                "cost": r["evaluation"]["cost"],
            }
            for arm, (_, _, r) in records.items()
        ]
        projected.update(
            comparison="SYNTHETIC_DETERMINISTIC_POLICY_ONLY",
            reverse_order="NOT_APPLICABLE_MISSING_PREREQUISITE",
            causal_gain=None,
            span_support=True,
        )
        Path(output).write_text(
            json.dumps(projected, ensure_ascii=False, indent=2), encoding="utf8"
        )
