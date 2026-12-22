import json
import os
from dataclasses import asdict
from pathlib import Path
from uuid import UUID

import pytest
from test_geo_sem_shadow import _diagnose
from test_r4a_semantic import decide
from test_wp11_plans import actor, build
from test_wp12_generation import enabled

from geo.application.content_errors import ContentError
from geo.application.evidence_review import review_evidence
from geo.experiments.source_preview_sem002 import restore
from geo.infrastructure.llm.budget import tenant_connection
from geo.infrastructure.storage.config import open_store

_ = actor
QUESTIONS = (
    ("2028考研应该什么时候开始准备？", "information"),
    ("北京新东方考研全年集训营怎么样？", "information"),
    ("北京新东方考研集训营适合哪些学生？", "definition"),
    ("考研全年集训营有哪些课程和服务？", "definition"),
    ("考研集训营和自己备考有什么区别？", "comparison"),
)


def test_sem002_retained_source_readonly(wp04, actor):
    source = os.getenv("GEO_SEM002_LOCAL_ARTICLE")
    output = os.getenv("GEO_SEM002_OUTPUT")
    project = wp04.project()
    enabled(wp04, project)
    wp04.client.app.state.wp12_semantic_mock_projects = (
        wp04.client.app.state.wp12_isolated_projects
    )
    headers = actor(project)
    raw = (
        Path(source).read_bytes()
        if source
        else (
            "# 城郊培训安排\n\n该服务面向以下人群：需要教师复核的初学者；"
            "已经完成练习且有正式邀请的学员。\n\n"
            "课程安排包括以下服务：一是基础核对，逐项检查材料；二是复核登记，教师统一确认。\n"
        ).encode()
    )
    base, blocks = _diagnose(
        wp04, project, headers, {"article_id": "sem002-case", "article": raw.decode()}
    )
    tenant = wp04.tenants[0]
    store = open_store(tenant)
    scope = UUID(project["project_id"])
    allow = frozenset({(tenant, scope)})
    if source:
        prior = (
            Path(os.environ["GEO_SEM002_PRIOR"])
            / "10_真实文章五问对照/仅块编号与评分.json"
        )
        selected = [
            [int(x["key"]) for x in record["ranking"]["R2"][:5]]
            for record in json.loads(prior.read_text(encoding="utf-8"))
        ]
        questions = QUESTIONS
    else:
        questions = (("适合哪些学生？", "definition"),)
        selected = [
            [b.block_index for b in blocks.values() if b.block_type == "PARAGRAPH"]
        ]
    export = []
    for n, ((query, intent), top) in enumerate(
        zip(questions, selected, strict=True), 1
    ):
        run = decide(wp04, headers, base, f"sem002-{n}", query, intent)
        plan = build(wp04, run, f"sem002-{n}-plan")
        assert plan.status_code in {200, 201}, plan.json()
        args = {
            "tenant": tenant,
            "project": scope,
            "run": UUID(run["decision_id"]),
            "query": query,
            "top_blocks": top,
            "allowlisted": allow,
        }
        with tenant_connection(wp04.db, tenant) as db:
            row = review_evidence(db, store, **args)
            with pytest.raises(ContentError):
                review_evidence(db, store, **(args | {"allowlisted": frozenset()}))
        form = row.display
        if form:
            assert restore(form) == raw and not form.publication_eligible
        refs = {ref for sub in row.result.subquestions for ref in sub.support_ids}
        export.append(
            {
                "question_no": n,
                "intent": intent,
                "intent_origin": "CALLER_FIXED_FOR_WP10",
                "original_sha256": row.source_sha256,
                "top3_blocks": top[:3],
                "top5_blocks": top,
                "evidence": [
                    {
                        k: v
                        for k, v in asdict(item).items()
                        if k
                        not in {
                            "text",
                            "object",
                            "audience",
                            "qualifiers",
                            "attribution",
                            "subject",
                        }
                    }
                    | {"qualifier_count": len(item.qualifiers)}
                    for item in row.observations
                    if item.evidence_id in refs
                ],
                "sufficiency": asdict(row.result),
                "decision": {
                    k: run.get(k)
                    for k in (
                        "action",
                        "selected_strategies",
                        "solver_status",
                        "execution_eligible",
                        "publication_eligible",
                    )
                },
                "strategies": [
                    {
                        k: c.get(k)
                        for k in (
                            "strategy_id",
                            "strategy_version",
                            "planning_eligible",
                            "rejection_reasons",
                            "semantic_diagnostics",
                            "missing_fact_types",
                            "frozen_profile_result",
                        )
                    }
                    for c in run["candidate_strategy_pool"]
                ],
                "slots": len(plan.json()["slots"]),
                "formal_candidate": "NOT_CREATED",
                "wp13_formal": "NOT_RUN_NO_REGISTERED_CANDIDATE",
                "shadow_preview": {
                    "operation": form.operation,
                    "hash": form.candidate_sha256,
                    "insertions": len(form.changes),
                    "fact_gate_component": form.wp13_component,
                    "restore_sha256": row.source_sha256,
                    "restore_exact": restore(form) == raw,
                }
                if form
                else None,
            }
        )
        if source and output and form:
            local = Path(output) / "07_原文与优化稿全文对照/仅限本机_真实原文与展示"
            local.mkdir(exist_ok=True, parents=True)
            (local / f"Q{n}_原文.md").write_bytes(raw)
            (local / f"Q{n}_研究预览.md").write_bytes(form.candidate)
            (local / f"Q{n}_源字节.diff").write_text(form.diff, encoding="utf-8")
    if source and output:
        dest = Path(output) / "04_真实文章五问逐项分析/脱敏五问实录.json"
        dest.parent.mkdir(exist_ok=True, parents=True)
        # References and reasons are preserved. The original and display never enter this file.
        for row in export:
            for sub in row["sufficiency"]["subquestions"]:
                sub["qualifiers_count"] = len(sub.pop("qualifiers"))
        dest.write_text(
            json.dumps(export, default=str, ensure_ascii=False, indent=2),
            encoding="utf-8",
        )
    else:
        assert export[0]["sufficiency"]["status"] == "SUPPORTED"
        assert export[0]["shadow_preview"]["restore_exact"]
