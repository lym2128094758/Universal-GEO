import json
import os
from dataclasses import asdict
from pathlib import Path
from uuid import UUID

from test_geo_sem_shadow import _diagnose
from test_r4a_semantic import decide
from test_sem002_review import QUESTIONS
from test_wp11_plans import actor, build
from test_wp12_generation import enabled

from geo.application.evidence_review import review_evidence
from geo.experiments.sentence_evidence import Support
from geo.experiments.source_preview_sem002 import restore
from geo.infrastructure.llm.budget import tenant_connection
from geo.infrastructure.storage.config import open_store

_ = actor
COUNTERFACTUAL = (
    ("白石继续教育中心考研集训营适合哪些人？", "definition", 2),
    ("北京新东方考研短期营有哪些服务？", "definition", 3),
    ("北京新东方考研集训营适合已经退休的工人吗？", "definition", 2),
    ("考研全年集训营有潜水训练服务吗？", "information", 3),
)


def test_sem002_r1_isolated_real_case_and_counterfactuals(wp04, actor):
    source = os.getenv("GEO_SEM002_R1_CASE")
    project = wp04.project()
    enabled(wp04, project)
    wp04.client.app.state.wp12_semantic_mock_projects = (
        wp04.client.app.state.wp12_isolated_projects
    )
    headers = actor(project)
    tenant = wp04.tenants[0]
    project_id = UUID(project["project_id"])
    if source:
        original = Path(source).read_bytes()
        history = Path(os.environ["GEO_SEM002_R1_HISTORY"])
        ranks = [
            [int(x["key"]) for x in y["ranking"]["R2"][:5]]
            for y in json.loads(history.read_text(encoding="utf-8"))
        ]
        questions = [(q, intent, ranks[i]) for i, (q, intent) in enumerate(QUESTIONS)]
        questions.extend(
            (q, intent, ranks[parent]) for q, intent, parent in COUNTERFACTUAL
        )
    else:
        original = (
            "# 移动设备展示\n\n蓝渠读屏器价格为150元。红栈充电盒价格为220元。\n\n"
            "蓝渠读屏器仅适用于以下人员：登过记的学员；完成训练的审阅员。\n"
        ).encode()
        questions = [
            ("蓝渠读屏器适合哪些人？", "definition", [2]),
            ("红栈充电盒适合哪些人？", "definition", [2]),
        ]
    base, blocks = _diagnose(
        wp04,
        project,
        headers,
        {"article_id": "sem002-r1-case", "article": original.decode()},
    )
    result = []
    for idx, (query, intent, top) in enumerate(questions, 1):
        run = decide(wp04, headers, base, f"sem002r1-{idx}", query, intent)
        plan = build(wp04, run, f"sem002r1-{idx}-plan")
        assert plan.status_code in {200, 201}, plan.json()
        with tenant_connection(wp04.db, tenant) as db:
            research = review_evidence(
                db,
                open_store(tenant),
                tenant=tenant,
                project=project_id,
                run=UUID(run["decision_id"]),
                query=query,
                top_blocks=top,
                allowlisted=frozenset({(tenant, project_id)}),
            )
        report = asdict(research.result)
        for part in report["subquestions"]:
            part["qualifier_count"] = len(part.pop("qualifiers"))
        supporting = {
            key for part in research.result.subquestions for key in part.support_ids
        }
        preview = research.display
        if preview:
            assert restore(preview) == original
        result.append(
            {
                "query_no": idx,
                "top3": top[:3],
                "top5": top,
                "query_class": "COUNTERFACTUAL" if source and idx > 5 else "ORIGINAL",
                "source_sha256": research.source_sha256,
                "judgment": report,
                "evidence": [
                    {
                        "evidence_id": str(e.evidence_id),
                        "sentence_id": str(e.sentence_id),
                        "byte_start": e.byte_start,
                        "byte_end": e.byte_end,
                        "block_index": blocks[str(e.block_id)].block_index,
                        "subject": e.subject,
                        "binding": e.subject_binding,
                        "attribute": e.predicate,
                        "source_forms": e.subject_forms,
                        "context_block_indices": [
                            blocks[str(b)].block_index for b in e.context_block_ids
                        ],
                    }
                    for e in research.observations
                    if e.evidence_id in supporting
                ],
                "formal_action": run["action"],
                "formal_selected": run["selected_strategies"],
                "formal_execution": run["execution_eligible"],
                "formal_slots": len(plan.json()["slots"]),
                "formal_wp13": "NOT_RUN_NO_REGISTERED_CANDIDATE",
                "preview": None
                if not preview
                else {
                    "component": preview.wp13_component,
                    "candidate_sha256": preview.candidate_sha256,
                    "insertions": len(preview.changes),
                    "restored": True,
                },
            }
        )
    if source:
        assert (
            result[2]["judgment"]["status"]
            == result[3]["judgment"]["status"]
            == Support.SUPPORTED
        )
        assert [len(result[i]["evidence"]) for i in (2, 3)] == [3, 6]
        assert len({e["subject"] for i in (2, 3) for e in result[i]["evidence"]}) == 1
        assert all(
            r["judgment"]["status"] != Support.SUPPORTED and not r["evidence"]
            for r in result[5:]
        )
        if output := os.getenv("GEO_SEM002_R1_OUTPUT"):
            dest = Path(output) / "07_真实文章五问与反事实测试/隔离实库九问.json"
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_text(
                json.dumps(result, ensure_ascii=False, default=str, indent=2),
                encoding="utf-8",
            )
    else:
        assert result[0]["judgment"]["status"] == Support.SUPPORTED
        assert result[1]["judgment"]["status"] == Support.UNKNOWN
