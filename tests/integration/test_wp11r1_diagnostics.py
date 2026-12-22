"""Automatic PostgreSQL regression corpus. Every article and label is fictional."""

import json
import os
from pathlib import Path
from uuid import UUID

from sqlalchemy import text
from test_article_diagnosis import _confirm, _draft, _import, _reviewed_material
from test_wp10_decisions import submit
from test_wp11_plans import build

from geo.decision.context_supply import overlap_signal, target_overlap
from geo.decision.scheme_zero import _relations
from geo.decision.solver_cpsat import Option
from geo.infrastructure.db.repos.strategy_repo import read_graph
from geo.strategies.predicates import Signal

INDUSTRIES = (
    ("教育培训", "虚构青松研修", "报名及课程"),
    ("消费电子", "虚构随风耳机", "配件与规格"),
    ("工业设备", "虚构岩岭机床", "安装和维护"),
    ("软件SaaS", "虚构梯田云", "账号和权限"),
    ("旅游服务", "虚构月湾旅社", "行程与交通"),
    ("科普", "虚构云栖科普馆", "活动与说明"),
)


def _counts(rows, no_op):
    items = [
        c
        for r in rows
        for c in r["decision"]["candidate_strategy_pool"]
        if no_op or c["strategy_id"] != "STR_CORE_0018"
    ]
    labels = [
        (
            row["expect_price_recall"],
            next(
                c
                for c in row["decision"]["candidate_strategy_pool"]
                if c["strategy_id"] == "STR_CORE_0008"
            )["candidate_eligible"],
        )
        for row in rows
    ]
    atoms = [c["truth"] for item in items for c in item["conditions"]]
    protection = [row for row in rows if row["expected_hold"]]
    return {
        "atomic_predicate_supply": [sum(a != "UNKNOWN" for a in atoms), len(atoms)],
        "rule_determinate": [
            sum(
                c["required"] != "UNKNOWN" and c["excluded"] != "UNKNOWN" for c in items
            ),
            len(items),
        ],
        "unknown_rejection": [
            sum("DSL_UNKNOWN" in c["rejection_reasons"] for c in items),
            len(items),
        ],
        "triggered": [sum(c["candidate_eligible"] for c in items), len(items)],
        "labeled_price_positive_recall": [
            sum(e and o for e, o in labels),
            sum(e for e, _ in labels),
        ],
        "labeled_price_negative_trigger": [
            sum(not e and o for e, o in labels),
            sum(not e for e, _ in labels),
        ],
        "labeled_protection_hold": [
            sum(r["decision"]["action"] == "HOLD_PUBLISH" for r in protection),
            len(protection),
        ],
        "formed_plan": [sum("plan" in row["plan_response"] for row in rows), len(rows)],
        "formed_edit_slots": [
            sum(bool(row["plan_response"].get("slots")) for row in rows),
            len(rows),
        ],
    }


def test_30_automatic_article_diagnosis_and_plans(wp04, reviews):
    project = wp04.project()
    origin = "星河学院发布了虚构试验台账。"
    imported = _import(wp04, project, "r1-dispute", origin, "text")
    material = _reviewed_material(wp04, reviews, project, imported)
    fact = _confirm(
        wp04,
        reviews,
        _draft(
            wp04,
            reviews,
            project,
            material,
            origin,
            origin,
            "numeric_spec",
            "fixture-r1-disputed",
        ),
    )
    with wp04.db.begin() as db:
        db.execute(
            text(
                "UPDATE geo_core.factual_claims SET claim_status='DISPUTED' WHERE claim_id=:id"
            ),
            {"id": UUID(fact["claim_id"])},
        )
        brand = db.execute(
            text("""
            INSERT INTO geo_core.brands(tenant_id,brand_name) VALUES (:tenant,'虚构矩阵品牌') RETURNING brand_id
        """),
            {"tenant": wp04.tenants[0]},
        ).scalar_one()
        db.execute(
            text(
                "UPDATE geo_core.content_portfolios SET brand_id=:brand WHERE portfolio_id=:project"
            ),
            {"brand": brand, "project": UUID(project["project_id"])},
        )
        cluster = db.execute(
            text("""INSERT INTO geo_core.query_clusters(tenant_id,cluster_name,intent_type)
                 VALUES (:tenant,'fictional WP11-R1 comparison','comparison') RETURNING query_cluster_id"""),
            {"tenant": wp04.tenants[0]},
        ).scalar_one()
        query = db.execute(
            text("""INSERT INTO geo_core.user_queries(tenant_id,query_cluster_id,raw_user_query)
                 VALUES (:tenant,:cluster,'虚构产品如何比较？') RETURNING query_id"""),
            {"tenant": wp04.tenants[0], "cluster": cluster},
        ).scalar_one()

    rows = []
    for sector, name, theme in INDUSTRIES:
        docs = (
            (f"{name}提供{theme}。\n\n本页说明适用人群及基本流程。", False, False),
            (f"{name}的{theme}服务售价3000元。\n\n有效期间请核对价目表。", True, False),
            (
                f"{name}的{theme}是指资料中说明的流程。\n\n{name}的要点需查阅目录。",
                False,
                False,
            ),
            (
                f"{name}的{theme}说明重复。🙂\n\n{name}的{theme}说明重复。🙂",
                False,
                False,
            ),
            (
                f"{name}与星河学院发布{theme}。\n\n两份参数说明存在待裁决差异。",
                False,
                True,
            ),
        )
        for content, price, hold in docs:
            key = f"r1-{len(rows)}"
            if len(rows) % 5 == 3:
                content = (
                    "# 虚构资料简报\n\n"
                    + content
                    + (
                        "\n\n| 类目 | 说明 |\n| --- | --- |\n| 重复 | 重复 |"
                        "\n\n| 表名 | 备注 |\n| --- | --- |\n| 说明 | 🙂 |"
                    )
                )
            elif len(rows) % 5 == 0:
                content = "# 资料简报\n\n" + content
            article = _import(wp04, project, key, content, "markdown")
            payload = {
                "project_id": project["project_id"],
                "article_version_id": article["version_id"],
            }
            diagnosis = wp04.client.post(
                f"/articles/{article['source_article_id']}/diagnose",
                json=payload,
                headers=wp04.headers(key + "-diagnosis"),
            )
            assert diagnosis.status_code == 200, diagnosis.json()
            payload["feature_snapshot_id"] = diagnosis.json()["diagnosis_id"]
            decision = submit(wp04, key, payload | {"query_id": str(query)})
            assert decision["simulation_context"] is None
            assert (
                decision["context_supply"]["query.intent_type"]["source"]
                == "TENANT_PIT_QUERY_CLUSTER"
            )
            candidate = next(
                c
                for c in decision["candidate_strategy_pool"]
                if c["strategy_id"] == "STR_CORE_0008"
            )
            assert candidate["candidate_eligible"] == price, candidate
            if hold:
                assert decision["action"] == "HOLD_PUBLISH"
            response = build(wp04, decision, key + "-plan")
            assert response.status_code == 201, response.json()
            rows.append(
                {
                    "industry": sector,
                    "input": content,
                    "expect_price_recall": price,
                    "expected_hold": hold,
                    "decision": decision,
                    "plan_response": response.json(),
                }
            )
    assert len(rows) == 30
    if output := os.getenv("GEO_WP11R1_OUTPUT"):
        dest = Path(output)
        dest.mkdir(parents=True, exist_ok=True)
        bundle = {
            "fictional": True,
            "simulation_context_used": False,
            "all18": _counts(rows, True),
            "content17": _counts(rows, False),
            "cases": rows,
        }
        (dest / "WP11_R1_自动诊断30篇_Mock.json").write_text(
            json.dumps(bundle, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )


def test_actual_relation_resolution(knowledge):
    assert target_overlap(["same"], ["same"]) is True
    assert target_overlap(["left"], ["right"]) is False
    assert target_overlap([], ["right"]) is None
    one, two, four, thirteen, fourteen = (f"STR_CORE_{n:04}" for n in (1, 2, 4, 13, 14))
    options = tuple(
        Option(key, 0.1, n, 0, 0, 0)
        for n, key in enumerate((one, two, four, thirteen, fourteen))
    )
    with knowledge() as service:
        graph = read_graph(service.db)
    assert len(graph.edges) == 32
    for targets, want_exclude in [
        ((["b"], ["b"]), True),
        ((["a"], ["b"]), False),
        (([], ["b"]), True),
    ]:
        overlap = overlap_signal(
            [
                {"strategy_id": one, "target_block_ids": targets[0]},
                {"strategy_id": two, "target_block_ids": targets[1]},
            ]
        )
        limits, unknown = _relations(
            graph,
            {
                "ctx.same_target_block": overlap,
                "query.intent_type": Signal("comparison"),
            },
            options,
        )
        assert ((one, two) in limits.excludes) is want_exclude
        assert (four, fourteen) in limits.requires and (
            thirteen,
            four,
        ) in limits.requires
        assert (fourteen, four) not in limits.requires and not unknown
    limits, unknown = _relations(
        graph, {"query.intent_type": Signal("definition")}, options
    )
    assert (four, fourteen) not in limits.requires and fourteen not in unknown
