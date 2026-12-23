"""GEO-EXEC-001 signed local decisions, confirmed evidence, generation and WP13."""

import json
import os
from pathlib import Path
from uuid import UUID

import pytest
from sqlalchemy import text
from test_article_diagnosis import _confirm, _draft, _import, _reviewed_material
from test_wp11_plans import actor, build, review
from test_wp12_generation import enabled, post

from geo.experiments.exec001_pair import record_pair
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding
from geo.infrastructure.storage.config import open_store

_ = actor
ASSET = Path(__file__).resolve().parents[2] / "configs" / "benchmark"
ENTITY = "榆雷监测器"
QUOTE = "榆雷监测器连续记录时长为18小时，测试工况为室温20℃且关闭无线传输。"
FIRST_SUMMARY_FACT = "柏盏夜校仅向已完成基础登记的本街道居民开放周末实践班。"
SECOND_SUMMARY_FACT = "柏盏夜校提供教师示范、分组演练与课后作业点评。"


def joint_article():
    education = (
        (ASSET / "geo_exec001_education.md").read_text(encoding="utf-8-sig").strip()
    )
    title = "## 报名与分班"
    return education.replace(title, f"{ENTITY}连续记录时长为18小时。\n\n{title}", 1) + (
        "\n\n### 课堂设备工况记录\n\n" + QUOTE
    )


def experiment_inputs(case):
    if case == "unit":
        return (
            "这台监测器的连续记录时长用什么单位？",
            {"duration": (("榆雷监测器连续记录时长为18小时。",), {"unit": "小时"})},
            {
                "peer": "拓弯监测器连续记录时长为18小时。",
                "old": "旧款监测器连续记录时长为18分钟。",
            },
        )
    if case == "condition":
        return (
            "这台监测器能连续记多久？要在什么测试条件下？",
            {
                "duration_under_conditions": (
                    (
                        QUOTE,
                        "榆雷监测器连续记录时长为18小时（测试工况为室温20℃且关闭无线传输）。",
                    ),
                    {"temperature": "室温20℃", "radio": "关闭无线传输"},
                )
            },
            {
                "peer": "拓弯监测器连续记录时长为18小时，测试时打开无线传输且使用外置电池。",
                "older": "榆雷监测器外壳改版说明。老型号的数据归医疗试验处。",
                "wrong": "振动监测说明：高频测试只用于校验量具。",
            },
        )
    return (
        "周末实践课收哪些报名者，提供哪些课堂支持？",
        {
            "entry": (
                (FIRST_SUMMARY_FACT,),
                {"location": "本街道居民", "registered": "已完成基础登记"},
            ),
            "content": ((SECOND_SUMMARY_FACT,), {}),
        },
        {
            "peer": "梧池实训馆提供教师示范、分组演练与课后作业点评，夜间班无需住区登记。",
            "beginner": "素描初学课周末练习，上课时间由社团通知。",
            "condition": "附近教室由社区按时段分配，外地居民也可以预约参观。",
        },
    )


def setup(wp04, actor, case, body, *, attested=True, entity=None):
    brand = None
    if entity:
        with wp04.db.begin() as db:
            brand = db.scalar(
                text(
                    "INSERT INTO geo_core.brands(tenant_id,brand_name) VALUES (:tenant,:name) RETURNING brand_id"
                ),
                {"tenant": wp04.tenants[0], "name": entity},
            )
    p = wp04.client.post(
        "/projects",
        headers=wp04.headers(f"project-{case}"),
        json={
            "name": f"隔离合成-{case}",
            "project_config": {"isolated_unpublished": attested},
            "brand_id": str(brand) if brand else None,
        },
    )
    assert p.status_code == 201, p.json()
    project = p.json()
    headers = actor(project)
    enabled(wp04, project)
    wp04.client.app.state.wp12_exec001_projects = {
        (wp04.tenants[0], UUID(project["project_id"]))
    }
    article = _import(wp04, project, f"article-{case}", body)
    return project, headers, article


def decision(wp04, case, project, headers, article):
    scope = {
        "project_id": project["project_id"],
        "article_version_id": article["version_id"],
    }
    diagnosis = wp04.client.post(
        f"/articles/{article['source_article_id']}/diagnose",
        headers=headers(f"diagnose-{case}"),
        json=scope | {"diagnosis_config": {"parser_version": "wp08-ir-3"}},
    )
    assert diagnosis.status_code == 200, diagnosis.json()
    accepted = wp04.client.post(
        "/optimization-runs",
        headers=headers(f"decision-{case}"),
        json=scope
        | {
            "feature_snapshot_id": diagnosis.json()["diagnosis_id"],
            "optimization_mode": "KNOWLEDGE_ENHANCED",
        },
    )
    assert accepted.status_code == 202, accepted.json()
    detail = wp04.client.get(
        f"/optimization-runs/{accepted.json()['run_id']}", headers=wp04.headers()
    )
    assert detail.status_code == 200, detail.json()
    return detail.json(), diagnosis.json()


def execute(wp04, case, report, headers):
    planned = build(wp04, report, f"plan-{case}")
    assert planned.status_code == 201, planned.json()
    plan = planned.json()
    no_review = post(wp04, report, plan, headers(f"unapproved-{case}"))
    assert no_review.status_code == 409, no_review.json()
    approved = review(wp04, report, plan, headers(f"approve-{case}", 1))
    assert approved.status_code == 200, approved.json()
    reply = post(wp04, report, plan, headers(f"run-{case}"))
    assert reply.status_code == 200, reply.json()
    receipt = reply.json()
    assert receipt["status"] == "SUCCEEDED", receipt
    assert post(wp04, report, plan, headers(f"run-{case}")).json() == receipt
    candidate = receipt["candidate_version_id"]
    diff = wp04.client.get(
        f"/article-versions/{candidate}/diff",
        params={"project_id": report["project_id"]},
        headers=headers(f"diff-{case}"),
    )
    assert diff.status_code == 200, diff.json()
    checked = wp04.client.post(
        f"/article-versions/{candidate}/verify",
        json={"project_id": report["project_id"]},
        headers=headers(f"verify-{case}", 1),
    )
    assert checked.status_code == 200, checked.json()
    return {
        "plan": plan,
        "approval": approved.json(),
        "receipt": receipt,
        "diff": diff.json(),
        "wp13": checked.json(),
    }


def save(case, data):
    if path := os.getenv("GEO_EXEC001_SYNTHETIC_OUTPUT"):
        path = Path(path)
        path.mkdir(parents=True, exist_ok=True)
        (path / f"{case}.json").write_text(
            json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )


@pytest.mark.parametrize(
    ("case", "asset", "operations"),
    [
        ("summary", "geo_exec001_education.md", ["OP_02B"]),
        ("condition", "geo_exec001_industrial.md", ["OP_06B"]),
        ("unit", "geo_exec001_industrial.md", ["OP_06A"]),
        ("missing", "geo_exec001_missing.md", []),
        ("joint", None, ["OP_06B", "OP_02B"]),
    ],
)
def test_exec001_signed_pipeline(wp04, actor, reviews, case, asset, operations):
    body = (
        (ASSET / asset).read_text(encoding="utf-8-sig").strip()
        if asset
        else joint_article()
    )
    if case == "unit":
        body = body.replace(
            "榆雷监测器连续记录时长为18小时。",
            "榆雷监测器仅在预先登记的固定台位使用。\n\n榆雷监测器连续记录时长为18。",
            1,
        ).replace(QUOTE, "榆雷监测器连续记录时长为18小时。")
    project, headers, article = setup(
        wp04, actor, case, body, entity=ENTITY if case != "summary" else None
    )
    if case in {"condition", "joint", "unit"}:
        quote = "榆雷监测器连续记录时长为18小时。" if case == "unit" else QUOTE
        material = _reviewed_material(wp04, reviews, project, article)
        _confirm(
            wp04,
            reviews,
            _draft(
                wp04,
                reviews,
                project,
                material,
                body,
                quote,
                "condition_spec",
                18,
                subject=ENTITY,
                unit="小时",
            ),
        )
    report, diagnosis = decision(wp04, case, project, headers, article)
    data = {
        "synthetic": True,
        "source": body,
        "decision": report,
        "diagnosis": diagnosis,
    }
    if not operations:
        save(case, data)
        assert report["action"] == "REQUEST_MISSING_FACTS", report["rejection_reasons"]
        return
    save(case, data)
    data.update(execute(wp04, case, report, headers))
    save(case, data)
    assert sorted(p["operation_id"] for p in data["receipt"]["patches"]) == sorted(
        operations
    )
    assert (
        not data["receipt"]["is_mock"]
        and data["receipt"]["result"]["api_cost_cny"] == 0
    )
    assert data["wp13"]["deterministic_status"] == "PASS", data["wp13"]
    assert data["wp13"]["validators"]["nli"]["status"] == "NOT_RUN"
    assert not data["wp13"]["publication_eligible"]
    restored = data["diff"]["after"].encode()
    for patch in sorted(
        data["receipt"]["patches"], key=lambda p: p["original_byte_start"]
    ):
        left = patch["original_byte_start"]
        replacement = patch["after"].encode()
        assert restored[left : left + len(replacement)] == replacement
        restored = (
            restored[:left]
            + patch["before"].encode()
            + restored[left + len(replacement) :]
        )
    assert restored == body.encode()
    assert data["diff"]["before"] == body
    assert data["diff"]["after"] != body
    data["source_restored"] = True
    query, facts, competition = experiment_inputs(case)
    provider = None
    if cache := os.getenv("GEO_EXEC001_BGE"):
        files = Path(cache)
        provider = LocalOnnxEmbedding(
            files / "model_quantized.onnx",
            files / "tokenizer.json",
            provider_version=files.name,
        )
    study = record_pair(
        wp04.db,
        open_store(wp04.tenants[0]),
        wp04.tenants[0],
        UUID(project["project_id"]),
        UUID(data["receipt"]["candidate_version_id"]),
        query=query,
        facts=facts,
        competitors=competition,
        provider=provider,
    )
    assert all(
        x["settled"]["expected"] == len(x["observation_hashes"]) == 2
        for x in study.values()
    )
    data.update(
        query=query,
        frozen_references=facts,
        fixed_competition=competition,
        studies=study,
    )
    save(case, data)


@pytest.mark.parametrize(
    ("index", "expected"),
    [
        (0, "NO_OP"),
        (1, "NO_OP"),
        (2, "NO_OP"),
        (3, "NO_OP"),
        (4, "NO_OP"),
        (5, "NO_OP"),
        (6, "NO_OP"),
        (7, "HOLD_PUBLISH"),
    ],
)
def test_exec001_negative_cohort(wp04, actor, reviews, index, expected):
    manifest = [
        "R1-LONG-01",
        "R1-LONG-13",
        "R1-LONG-18",
        "R1-LONG-23",
        "R1-LONG-29",
        "R1-LONG-10",
    ]
    if index < len(manifest):
        record = next(
            json.loads(line)
            for line in (ASSET / "geo_hard_bench_002_synthetic_competitors.jsonl")
            .read_text(encoding="utf-8-sig")
            .splitlines()
            if json.loads(line)["article_id"] == manifest[index]
        )
        source = record["article"]
        entity = None
    elif index == 6:
        source = (
            (ASSET / "geo_exec001_education.md").read_text(encoding="utf-8-sig").strip()
        )
        entity = None
    else:
        source = (
            (ASSET / "geo_exec001_industrial.md")
            .read_text(encoding="utf-8-sig")
            .strip()
        )
        source += (
            "\n\n榆雷监测器连续记录时长为24小时，测试工况为室温20℃且关闭无线传输。"
        )
        entity = ENTITY
    case = f"cohort-{index}"
    project, headers, article = setup(
        wp04, actor, case, source, attested=index != 6, entity=entity
    )
    if index == 7:
        material = _reviewed_material(wp04, reviews, project, article)
        disputed = _confirm(
            wp04,
            reviews,
            _draft(
                wp04,
                reviews,
                project,
                material,
                source,
                QUOTE,
                "condition_spec",
                18,
                subject=ENTITY,
                unit="小时",
            ),
        )
        # Existing maintenance-only synthetic dispute state, as in WP10 tests.
        with wp04.db.begin() as db:
            db.execute(
                text(
                    "UPDATE geo_core.factual_claims SET claim_status='DISPUTED' WHERE claim_id=:id"
                ),
                {"id": UUID(disputed["claim_id"])},
            )
    report, diagnosis = decision(wp04, case, project, headers, article)
    save(
        case,
        {
            "synthetic": True,
            "source": source,
            "decision": report,
            "diagnosis": diagnosis,
        },
    )
    assert report["action"] == expected, report["rejection_reasons"]
    assert not report["selected_strategies"]
    assert not report["publication_eligible"]


@pytest.mark.parametrize(
    "fault", ["subject", "number", "unit", "scope", "time", "new_fact", "duplicate"]
)
def test_wp13_rederives_candidate_from_retained_source(
    wp04, actor, reviews, monkeypatch, fault
):
    from dataclasses import replace

    from geo.generation import exec001_source

    body = (ASSET / "geo_exec001_industrial.md").read_text(encoding="utf-8-sig").strip()
    project, headers, article = setup(wp04, actor, fault, body, entity=ENTITY)
    material = _reviewed_material(wp04, reviews, project, article)
    _confirm(
        wp04,
        reviews,
        _draft(
            wp04,
            reviews,
            project,
            material,
            body,
            QUOTE,
            "condition_spec",
            18,
            subject=ENTITY,
            unit="小时",
        ),
    )
    report, _ = decision(wp04, fault, project, headers, article)
    real = exec001_source.from_slot

    def injected(*args):
        result = real(*args)
        assert result is not None
        changes = {
            "subject": ("榆雷", "松雷"),
            "number": ("18", "48"),
            "unit": ("小时", "天"),
            "scope": ("且关闭无线传输", ""),
            "time": ("室温20℃", "室温30℃"),
            "new_fact": ("且关闭无线传输", "且免费维修"),
            "duplicate": ("且关闭无线传输", "且室温20℃"),
        }
        after = result.after.replace(*changes[fault], 1)
        if fault in {"subject", "number", "unit"}:
            after = after.replace("且关闭无线传输", "")
        return replace(result, after=after)

    # Only the executor is replaced for this negative fixture. The verifier still
    # imports and runs the true source program in the same request boundary.
    with monkeypatch.context() as local:
        from geo.generation import executor

        class FaultInjection:
            def __getattr__(self, key):
                return getattr(exec001_source, key)

            from_slot = staticmethod(injected)

        local.setattr(executor, "exec001_source", FaultInjection())
        plan = build(wp04, report, f"plan-{fault}").json()
        assert (
            review(wp04, report, plan, headers(f"approve-{fault}", 1)).status_code
            == 200
        )
        reply = post(wp04, report, plan, headers(f"run-{fault}"))
    receipt = reply.json()
    if reply.status_code == 200:
        checked = wp04.client.post(
            f"/article-versions/{receipt['candidate_version_id']}/verify",
            json={"project_id": project["project_id"]},
            headers=headers(f"verify-{fault}", 1),
        )
        assert checked.status_code == 200, checked.json()
        assert checked.json()["deterministic_status"] == "BLOCKED", checked.json()
        assert "WP13_EXEC001_SOURCE_PROOF_INVALID" in checked.json()["violation_codes"]
        assert not checked.json()["publication_eligible"]
        proof = checked.json()
    else:
        # A proposal that already exceeds the frozen edit cap fails even earlier.
        assert receipt["code"] == "ERR_GENERATION_BUDGET", receipt
        proof = {"earlier_gate": receipt["code"]}
    save(
        f"attack-{fault}",
        {
            "synthetic": True,
            "case_type": "SECURITY_NEGATIVE",
            "receipt": receipt,
            "outcome": proof,
        },
    )


def test_revoked_condition_cannot_execute_or_enter_experiment(wp04, actor, reviews):
    body = (ASSET / "geo_exec001_industrial.md").read_text(encoding="utf-8-sig").strip()
    project, headers, article = setup(wp04, actor, "revoked", body, entity=ENTITY)
    material = _reviewed_material(wp04, reviews, project, article)
    _confirm(
        wp04,
        reviews,
        _draft(
            wp04,
            reviews,
            project,
            material,
            body,
            QUOTE,
            "condition_spec",
            18,
            subject=ENTITY,
            unit="小时",
        ),
    )
    report, _ = decision(wp04, "revoked", project, headers, article)
    plan = build(wp04, report, "plan-revoked").json()
    assert review(wp04, report, plan, headers("approve-revoked", 1)).status_code == 200
    revoke = wp04.client.post(
        f"/materials/{material}/revoke",
        json={"reason": "合成资料撤权反例"},
        headers=reviews("revoke"),
    )
    assert revoke.status_code == 200, revoke.json()
    rejected = post(wp04, report, plan, headers("run-revoked"))
    assert rejected.status_code in {403, 409} and rejected.json()["code"] in {
        "ERR_TENANT_FORBIDDEN",
        "ERR_PLAN_FACT_UNAVAILABLE",
    }, rejected.json()
    save(
        "attack-revoked",
        {
            "synthetic": True,
            "case_type": "SECURITY_NEGATIVE",
            "outcome": rejected.json(),
        },
    )


def test_five_query_private_replay(wp04, actor):
    from hashlib import sha256

    from geo.application.evidence_review import review_evidence
    from geo.infrastructure.llm.budget import tenant_connection

    path = os.getenv("GEO_EXEC001_PRIVATE_ARTICLE")
    real = bool(path)
    source = (
        Path(path).read_bytes()
        if path
        else (ASSET / "geo_exec001_education.md").read_bytes()
    )
    questions = (
        (
            ("2028考研应该什么时候开始准备？", "howto"),
            ("北京新东方考研全年集训营怎么样？", "review"),
            ("北京新东方考研集训营适合哪些学生？", "definition"),
            ("考研全年集训营有哪些课程和服务？", "definition"),
            ("考研集训营和自己备考有什么区别？", "comparison"),
        )
        if real
        else (
            ("周末实践班适合哪些居民？", "definition"),
            ("有没有课后支持？", "definition"),
            ("怎样办理报名？", "howto"),
            ("有补练服务吗？", "definition"),
            ("现场和录像怎么选？", "comparison"),
        )
    )
    body = source.decode("utf-8")
    historical = []
    if real and (trace := os.getenv("GEO_EXEC001_PRIVATE_RANKS")):
        historical = json.loads(Path(trace).read_text(encoding="utf-8-sig"))
        assert len(historical) == len(questions)
        assert all(
            row["source_sha256"] == sha256(source).hexdigest() for row in historical
        )
    project, headers, article = setup(
        wp04, actor, "private-replay", body, attested=False
    )
    scope = {
        "project_id": project["project_id"],
        "article_version_id": article["version_id"],
    }
    results = []
    for index, (question, intent) in enumerate(questions, 1):
        with wp04.db.begin() as db:
            cluster = db.scalar(
                text("""
                INSERT INTO geo_core.query_clusters(tenant_id,cluster_name,intent_type)
                VALUES (:tenant,:name,:intent) RETURNING query_cluster_id
            """),
                {"tenant": wp04.tenants[0], "name": f"case-{index}", "intent": intent},
            )
            query = db.scalar(
                text("""
                INSERT INTO geo_core.user_queries(tenant_id,query_cluster_id,raw_user_query)
                VALUES (:tenant,:cluster,:query) RETURNING query_id
            """),
                {"tenant": wp04.tenants[0], "cluster": cluster, "query": question},
            )
        request = scope | {"query_id": str(query)}
        diagnosis = wp04.client.post(
            f"/articles/{article['source_article_id']}/diagnose",
            headers=headers(f"private-diag-{index}"),
            json=request | {"diagnosis_config": {"parser_version": "wp08-ir-3"}},
        )
        assert diagnosis.status_code == 200, diagnosis.json()
        assert (
            diagnosis.json()["document_structure"]["content_sha256"]
            == sha256(source).hexdigest()
        )
        reply = wp04.client.post(
            "/optimization-runs",
            headers=headers(f"private-decision-{index}"),
            json=request
            | {
                "feature_snapshot_id": diagnosis.json()["diagnosis_id"],
                "optimization_mode": "KNOWLEDGE_ENHANCED",
            },
        )
        assert reply.status_code == 202, reply.json()
        decision_id = reply.json()["run_id"]
        report = wp04.client.get(
            f"/optimization-runs/{decision_id}", headers=wp04.headers()
        ).json()
        assert (
            report["context_supply"]["query.intent_type"]["source"]
            == "TENANT_PIT_QUERY_CLUSTER"
        )
        checked = build(wp04, report, f"private-plan-{index}")
        assert checked.status_code == 201, checked.json()
        assert not checked.json()["slots"]
        top = (
            [int(x["key"]) for x in historical[index - 1]["ranking"]["R2"][:5]]
            if historical
            else []
        )
        with tenant_connection(wp04.db, wp04.tenants[0]) as db:
            researched = review_evidence(
                db,
                open_store(wp04.tenants[0]),
                tenant=wp04.tenants[0],
                project=UUID(project["project_id"]),
                run=UUID(decision_id),
                query=question,
                top_blocks=top,
                allowlisted=frozenset({(wp04.tenants[0], UUID(project["project_id"]))}),
            )
        results.append(
            {
                "question_number": index,
                "intent": intent,
                "intent_origin": "ISOLATED_REVIEWER_QUERY_REGISTRY",
                "source_sha256": researched.source_sha256,
                "rank_source": "SEM001_FROZEN_REAL_BGE_REPLAY"
                if top
                else "STRUCTURAL_CANDIDATE_DISCOVERY",
                "ranked_block_indices": top,
                "question_support": researched.result.status,
                "semantic_evidence_locations": [
                    {
                        "predicate": e.predicate,
                        "bytes": [e.byte_start, e.byte_end],
                        "block_id": str(e.block_id),
                        "confidence": e.confidence,
                    }
                    for e in researched.observations
                    if any(
                        e.evidence_id in q.support_ids
                        for q in researched.result.subquestions
                    )
                ],
                "source_structure_suggestion": researched.display is not None,
                "wp10_action": report["action"],
                "strategies": report["selected_strategies"],
                "wp10_primary_rejection": {
                    k: report["rejection_reasons"].get(k)
                    for k in ("STR_CORE_0002", "STR_CORE_0006")
                },
                "wp11_slots": len(checked.json()["slots"]),
                "relevant_predicates": {
                    c["strategy_id"]: c["conditions"]
                    for c in report["candidate_strategy_pool"]
                    if c["strategy_id"] in {"STR_CORE_0002", "STR_CORE_0006"}
                },
                "context_high_traffic": report["context_supply"].get(
                    "ctx.high_traffic", {"value": None, "source": "UNAVAILABLE"}
                ),
                "wp12": "NOT_RUN",
                "wp13": "NOT_RUN",
            }
        )
    if real and (target := os.getenv("GEO_EXEC001_PRIVATE_SUMMARY")):
        dest = Path(target)
        dest.parent.mkdir(parents=True, exist_ok=True)
        dest.write_text(
            json.dumps(
                {"real_local_only": True, "rows": results}, ensure_ascii=False, indent=2
            )
            + "\n",
            encoding="utf8",
        )
