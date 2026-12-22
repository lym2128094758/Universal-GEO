"""R4A isolated API pipeline and closed-source provider fault injection."""

import json
import os
from hashlib import sha256
from pathlib import Path
from uuid import uuid4

from test_article_diagnosis import _import
from test_wp11_plans import actor, build, review
from test_wp12_generation import enabled, post

from geo.generation.semantic_templates import LEGACY_POLICY, variants
from geo.infrastructure.llm.adapter import Model, ModelError
from geo.infrastructure.llm.mock import MockLLMProviderAdapter

_ = actor
CASES = (
    (
        "0001",
        "仓储调度",
        "仓储调度由值班人员评估。结论：仓储调度只在原有装卸区内实施。",
    ),
    (
        "0002",
        "课程服务",
        "课程服务包括课前预习和课堂演练，所有课堂练习均由教务人员在现场说明。课程服务结束后由辅导老师登记练习完成情况，书面作业材料由学员在课堂内自行留存备查。",
    ),
    (
        "0003",
        "操作步骤",
        "问：自助复印机有哪些操作步骤？答：先放入原件，再选择纸张方向，最后确认预览。",
    ),
    ("0010", "恒杉配送", "服务主体：恒杉配送。该主体只接收已完成登记的配送订单。"),
    ("0014", "检修对象", "仅适用于携带有效登记凭证且完成岗前安全培训的检修对象。"),
)
SUPPORT = (
    "# 隔离合成资料\n\n"
    "电子凭据由指定负责人按活动名称分类。查阅完成后须登记资料去向，以便核对后续归档批次。\n\n"
    "非紧急记录按照原顺序移交。保管人员逐件清点签收，另存交接时间与领取凭证。\n\n"
    "工作用品来自本单位后勤柜。发现缺失应先登记物品编号，再按当前规则确认余量。\n\n"
    "移交物品限当班事项。已经封存的箱体无需拆开，由下一班见证人员保管。\n\n"
    "内部交接应顺序完成。接班前，记录交接开始时间和保管物品状态。遇到登记信息无法核对的情况，交接工作人员先联系负责接收的人，按照交接过程记下已确认的事项。\n\n"
    "现场工作依照值班册办理，临时文件保存在指定位置，列明保管人和存放日期。工作人员在离开前核对活动记录，发现差异时保存现有记录并提交现场主管处理。\n\n"
    "到岗人员在入口确认姓名，查阅日程后领取待办理的资料，完成工作后归还共用器材。负责人负责汇总当班事项，尚未处理的单据按交接规程移交下一班。\n\n"
)


def prepare(wp04, actor, rows=CASES):
    project = wp04.project()
    headers = actor(project)
    enabled(wp04, project)
    state = wp04.client.app.state
    state.wp12_semantic_legacy_replay = True
    state.wp12_semantic_mock_projects = set(state.wp12_isolated_projects)
    source = SUPPORT + "\n\n".join(row[2] for row in rows)
    article = _import(wp04, project, "synthetic-r4a", source)
    scope = {
        "project_id": project["project_id"],
        "article_version_id": article["version_id"],
    }
    diagnosis = wp04.client.post(
        f"/articles/{article['source_article_id']}/diagnose",
        json=scope | {"diagnosis_config": {"parser_version": "wp08-ir-3"}},
        headers=headers("diagnose"),
    )
    assert diagnosis.status_code == 200, diagnosis.json()
    base = scope | {
        "feature_snapshot_id": diagnosis.json()["diagnosis_id"],
        "optimization_mode": "SOURCE_SEMANTIC",
        "semantic_legacy_replay": True,
    }
    return source, state, headers, base


def decide(wp04, headers, base, key, query, intent="information"):
    response = wp04.client.post(
        "/optimization-runs",
        json=base | {"semantic_query": query, "query_intent": intent},
        headers=headers(key),
    )
    assert response.status_code == 202, response.json()
    result = wp04.client.get(
        f"/optimization-runs/{response.json()['run_id']}", headers=wp04.headers()
    )
    assert result.status_code == 200 and "solver_status" in result.json(), result.json()
    return result.json()


def mock_factory(fault=None):
    def factory(archive, slot, local):
        key, before = next(iter(local.items()))
        form = variants(
            slot["strategy_id"], before, slot["parameter_values"]["profile"]
        )[0]
        citation = []
        action = "replace"
        if fault == "number":
            form += "费用为880元。"
        elif fault == "fact":
            form += "相关服务全部经过独立认证。"
        elif fault == "qualifier":
            form = form.replace("且完成岗前安全培训", "")
        elif fault == "subject":
            form = form.replace("检修对象", "全部员工")
        elif fault == "oversized":
            form += "补充内容" * 250
        elif fault == "citation":
            citation = [str(uuid4())]
        elif fault == "target":
            key = str(uuid4())
        elif fault == "action":
            action = "insert_after"
        response = json.dumps(
            {
                "plan_id": archive["plan"]["plan_id"],
                "edits": [{"block_id": key, "action": action, "new_text": form}],
                "cited_fact_ids": citation,
                "self_check_frozen_intact": True,
            },
            ensure_ascii=False,
        )
        value = (
            "{"
            if fault == "malformed"
            else ModelError("ERR_PROVIDER_TIMEOUT", ambiguous=True)
            if fault == "timeout"
            else response
        )
        return MockLLMProviderAdapter(
            Model(
                provider="mock", name="r4a-fixture", config_version="1", is_mock=True
            ),
            [value] * 4,
        )

    return factory


def save(name, data):
    if target := os.getenv("GEO_R4A_TEST_OUTPUT"):
        (Path(target) / name).write_text(
            json.dumps(data, ensure_ascii=False, indent=2, default=str),
            encoding="utf-8",
        )


def test_same_article_five_strategies_and_different_queries(wp04, actor):
    source, state, headers, base = prepare(wp04, actor)
    state.wp12_mock_provider_factory = mock_factory()
    evidence = []
    for suffix, query, _ in CASES:
        strategy = "STR_CORE_" + suffix
        report = decide(wp04, headers, base, f"select-{suffix}", query)
        if suffix in {"0003", "0010"}:
            prerequisite = "STR_CORE_0013" if suffix == "0003" else "STR_CORE_0009"
            assert [prerequisite, strategy] in report["constraint_snapshot"]["requires"]
            assert strategy not in report["selected_strategies"]
            assert variants(
                strategy,
                next(row[2] for row in CASES if row[0] == suffix),
                LEGACY_POLICY,
            )
            evidence.append(
                {
                    "query": query,
                    "report": report,
                    "blocked": f"FROZEN_REQUIRES_{prerequisite}",
                }
            )
            continue
        assert report["selected_strategies"] == [strategy], (
            report["reason"],
            report["solver_inputs"],
            report["unselected_strategies"],
        )
        assert report["solver_status"] == "OPTIMAL"
        plan = build(wp04, report).json()
        assert len(plan["slots"]) == 1
        assert (
            review(wp04, report, plan, headers(f"approve-{suffix}", 1)).status_code
            == 200
        )
        reply = post(wp04, report, plan, headers(f"generate-{suffix}"))
        assert reply.status_code == 200, reply.json()
        result = reply.json()
        assert result["is_mock"] and result["status"] == "SUCCEEDED"
        assert result["fact_checks"][0]["evidence_spans"]
        candidate = result["candidate_version_id"]
        assert candidate and not result["publication_eligible"]
        diff = wp04.client.get(
            f"/article-versions/{candidate}/diff",
            params={"project_id": base["project_id"]},
            headers=headers(f"diff-{suffix}"),
        )
        assert diff.status_code == 200, diff.json()
        detail = diff.json()
        assert detail["before"] == source and detail["after"] != source
        patch = detail["patches"][0]
        edited = detail["after"].encode()
        start = patch["original_byte_start"]
        end = start + len(patch["after"].encode())
        restored = edited[:start] + patch["before"].encode() + edited[end:]
        assert sha256(restored).hexdigest() == result["source_sha256"]
        verify = wp04.client.post(
            f"/article-versions/{candidate}/verify",
            json={"project_id": base["project_id"]},
            headers=headers(f"verify-{suffix}", 1),
        )
        assert verify.status_code == 200 and not verify.json()["overall_pass"], (
            verify.json()
        )
        assert verify.json()["frozen_blocks_intact"]
        evidence.append(
            {
                "query": query,
                "report": report,
                "plan": plan,
                "candidate": detail,
                "wp13": verify.json(),
            }
        )
    queries = (
        ("备考时间", "howto"),
        ("课程服务", "information"),
        ("检修对象", "definition"),
        ("配送口碑", "review"),
        ("检修对象对比", "comparison"),
        ("配送定义", "definition"),
        ("操作步骤", "howto"),
        ("纸张参数", "information"),
        ("安全培训", "information"),
        ("仓储调度、课程服务及操作步骤", "information"),
        ("量子天线", "other"),
    )
    comparisons = [
        {
            "query": query,
            "intent": intent,
            "report": decide(wp04, headers, base, f"intent-{i}", query, intent),
        }
        for i, (query, intent) in enumerate(queries)
    ]
    assert comparisons[-1]["report"]["action"] == "NO_OP"
    assert (
        sum(row["eligible"] for row in comparisons[-2]["report"]["solver_inputs"]) >= 2
    )
    assert len(comparisons[-2]["report"]["selected_strategies"]) >= 2
    assert ["STR_CORE_0004", "STR_CORE_0014"] in comparisons[4]["report"][
        "constraint_snapshot"
    ]["requires"]
    assert "STR_CORE_0014" not in comparisons[4]["report"]["selected_strategies"]
    save("五策略与11查询_Mock.json", {"evidence": evidence, "comparisons": comparisons})


def test_mode_b_refuses_provider_faults_and_revoked_scope(wp04, actor):
    _, state, headers, base = prepare(wp04, actor)
    report = decide(wp04, headers, base, "scope", "检修对象")
    plan = build(wp04, report).json()
    assert post(wp04, report, plan, headers("unapproved")).status_code == 409
    assert review(wp04, report, plan, headers("approved", 1)).status_code == 200
    expected = {
        "malformed": "ERR_GENERATION_RESPONSE_INVALID",
        "number": "ERR_GENERATION_SEMANTIC_PROOF",
        "fact": "ERR_GENERATION_SEMANTIC_PROOF",
        "qualifier": "ERR_GENERATION_SEMANTIC_PROOF",
        "subject": "ERR_GENERATION_SEMANTIC_PROOF",
        "oversized": "ERR_GENERATION_SEMANTIC_PROOF",
        "citation": "ERR_GENERATION_SEMANTIC_PROOF",
        "target": "ERR_GENERATION_TARGET_FORBIDDEN",
        "action": "ERR_GENERATION_ACTION_FORBIDDEN",
        "timeout": "ERR_PROVIDER_TIMEOUT",
    }
    audit = {}
    for fault, code in expected.items():
        state.wp12_mock_provider_factory = mock_factory(fault)
        result = post(wp04, report, plan, headers(fault))
        assert result.status_code == 409 and result.json()["code"] == code, (
            fault,
            result.json(),
        )
        audit[fault] = result.json()
    no_budget = decide(
        wp04,
        headers,
        base | {"budget": {"edit_basis_points": 0}},
        "zero-budget",
        "检修对象",
    )
    assert no_budget["action"] == "NO_OP" and not no_budget["selected_strategies"]
    state.wp12_semantic_mock_projects = set()
    assert post(wp04, report, plan, headers("revoked")).status_code == 403
    with wp04.db.connect() as db:
        from sqlalchemy import text

        assert (
            db.scalar(
                text(
                    "SELECT count(*) FROM geo_core.article_versions WHERE origin_type='system_generated'"
                )
            )
            == 0
        )
    save("故障注入_Mock.json", audit)
