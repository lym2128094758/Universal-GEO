"""Fictional diagnostics and planning through the same API as historical cases."""

import json
import os
from pathlib import Path

from sqlalchemy import text
from test_article_diagnosis import _confirm, _draft, _import, _reviewed_material
from test_wp10_decisions import submit
from test_wp11_plans import build
from test_wp11r1_diagnostics import INDUSTRIES

INTENTS = ("definition", "comparison", "howto", "troubleshooting", "review")


def test_multisector_diagnosis_and_planning(wp04, reviews):
    projects = []
    for n in range(3):
        response = wp04.client.post(
            "/projects",
            json={"name": f"虚构场景{n}"},
            headers=wp04.headers(f"r2-project-{n}"),
        )
        assert response.status_code == 201, response.json()
        projects.append(response.json())
    for project, conflict in zip(projects[1:], (False, True), strict=True):
        source = "虚构岩岭机床额定功率为500W。"
        original = _import(
            wp04,
            project,
            f"r2-fact-{conflict}",
            source + ("初稿。" if conflict else "审签稿。"),
            "text",
        )
        material = _reviewed_material(
            wp04,
            lambda key, case=conflict: reviews(f"r2-{case}-{key}"),
            project,
            original,
        )
        fact = _confirm(
            wp04,
            reviews,
            _draft(
                wp04,
                reviews,
                project,
                material,
                source,
                source,
                "numeric_spec",
                f"r2-fact-{conflict}",
                subject="虚构岩岭机床",
            ),
        )
        if conflict:
            with wp04.db.begin() as db:
                db.execute(
                    text(
                        "UPDATE geo_core.factual_claims SET claim_status='DISPUTED' WHERE claim_id=:id"
                    ),
                    {"id": fact["claim_id"]},
                )
    queries = {}
    with wp04.db.begin() as db:
        for intent in INTENTS:
            cid = db.execute(
                text("""
                INSERT INTO geo_core.query_clusters(tenant_id,cluster_name,intent_type)
                VALUES (:tenant,:intent,:intent) RETURNING query_cluster_id
            """),
                {"tenant": wp04.tenants[0], "intent": intent},
            ).scalar_one()
            queries[intent] = str(
                db.execute(
                    text("""
                INSERT INTO geo_core.user_queries(tenant_id,query_cluster_id,raw_user_query)
                VALUES (:tenant,:cid,:query) RETURNING query_id
            """),
                    {
                        "tenant": wp04.tenants[0],
                        "cid": cid,
                        "query": f"虚构需求 {intent}",
                    },
                ).scalar_one()
            )

    rows = []
    forms = (
        "本页解释受理条件与办理流程。",
        "价格为860元，实际金额请以有效价目表为准。",
        "先核对使用记录，再联系服务台。遇到异常时保留原始记录。",
        "常见情况是填写内容不完整，请先检查资料。",
        "本页只记录功能边界，未验证可用性和效果。",
        "下表列出材料与受理渠道。\n\n| 材料 | 渠道 |\n| --- | --- |\n| 说明 | 邮件 |",
        "下表保留数值记录。\n\n| 栏目 | 示例 |\n| --- | --- |\n| 期限 | 30分钟 |",
        "先比对历史材料。\n\n```text\n受保护的原始记录\n```",
        "虚构岩岭机床资料给出额定功率，最终数值须经审核。",
        "详细步骤如下。\n\n"
        + "查阅资料后记录尚待确认的问题。必要时联系维护人员。\n\n" * 35,
    )
    for sector_index, (sector, name, topic) in enumerate(INDUSTRIES):
        for index, body in enumerate(forms):
            intent = INTENTS[(index + sector_index) % len(INTENTS)]
            project = projects[2 if index == 8 else 1 if index in (5, 6) else 0]
            article = f"# {name}的{topic}\n\n{body}"
            key = f"r2-diverse-{len(rows)}"
            stored = _import(wp04, project, key, article, "markdown")
            request = {
                "project_id": project["project_id"],
                "article_version_id": stored["version_id"],
            }
            diagnosis = wp04.client.post(
                f"/articles/{stored['source_article_id']}/diagnose",
                json=request,
                headers=wp04.headers(key + "-diagnose"),
            )
            assert diagnosis.status_code == 200, diagnosis.json()
            decision = submit(
                wp04,
                key,
                request
                | {
                    "feature_snapshot_id": diagnosis.json()["diagnosis_id"],
                    "query_id": queries[intent],
                },
            )
            plan = build(wp04, decision, key + "-plan")
            assert plan.status_code == 201, plan.json()
            assert decision["query_intent_type"] == intent
            if index == 8:
                assert decision["action"] == "HOLD_PUBLISH"
            if index in (5, 6):
                facts_stage = next(
                    item for item in decision["stages"] if item["step"] == 4
                )
                assert facts_stage["visible_reviewed_facts"] == 1
            stage = next(item for item in decision["stages"] if item["step"] == 9)
            if stage["blocks_task_for_missing_facts"]:
                assert stage["candidate_fact_requests"]
                assert not any(
                    c["planning_eligible"] for c in decision["candidate_strategy_pool"]
                )
            rows.append(
                {
                    "industry": sector,
                    "intent": intent,
                    "original": article,
                    "diagnosis": diagnosis.json(),
                    "decision": decision,
                    "plan": plan.json(),
                }
            )
    assert len(rows) == len({row["original"] for row in rows}) == 60
    if directory := os.getenv("GEO_R2_CORPUS_OUTPUT"):
        path = Path(directory)
        path.mkdir(parents=True, exist_ok=True)
        (path / "60篇逐篇记录_MockBusiness.json").write_text(
            json.dumps(
                {"fictional": True, "cases": rows}, ensure_ascii=False, indent=2
            ),
            encoding="utf-8",
        )
