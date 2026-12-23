"""Exact source perturbations supplied by the GEO-EXEC-001-R1 design audit."""

import json
import os
from pathlib import Path
from uuid import UUID

import pytest
from test_geo_exec001_pipeline import actor, decision, execute, setup
from test_wp11_plans import build

from geo.document_processing.ir import parse_document
from geo.generation.exec001_source import summary

_ = actor
SOURCE = Path("configs/benchmark/geo_exec001_education.md")
SENTENCE = "柏盏夜校提供教师示范、分组演练与课后作业点评。"


@pytest.mark.parametrize("case", ["A", "B"])
def test_r1_full_semantic_regression(wp04, actor, case):
    original = SOURCE.read_text(encoding="utf-8").strip()
    source = (
        original.replace("## 课堂支持", "## 停办前的课堂支持", 1)
        if case == "A"
        else original.replace(
            SENTENCE, SENTENCE + "\n\n自本学期起上述服务已全部取消。", 1
        )
    )
    project, headers, article = setup(wp04, actor, "r1-" + case, source)
    raw = source.encode()
    ir = parse_document(
        raw,
        "markdown",
        version_id=UUID(article["version_id"]),
        tenant_id=wp04.tenants[0],
        source_uri="fixture:r1",
        parser_version="wp08-ir-3",
    )
    blocks = [
        {
            "block_id": str(b.block_id),
            "type": b.block_type,
            "byte_start": b.source_byte_start,
            "byte_end": b.source_byte_end,
            "frozen": False,
        }
        for b in ir.blocks
    ]
    component = summary(raw, ir, blocks)
    report, diagnosis = decision(wp04, "r1-" + case, project, headers, article)
    record = {
        "source": source,
        "component": component.after if component else None,
        "decision": report,
        "diagnosis": diagnosis,
    }
    before = os.getenv("GEO_R1_BASELINE") == "1"
    if before:
        assert component is not None and SENTENCE in component.after
        assert "STR_CORE_0002" in report["selected_strategies"], report[
            "rejection_reasons"
        ]
        record.update(execute(wp04, "r1-" + case, report, headers))
        assert record["wp13"]["deterministic_status"] == "PASS", record["wp13"]
    else:
        response = build(wp04, report, "r1-plan-" + case)
        assert response.status_code == 201, response.json()
        plan = response.json()
        record["plan"] = plan
        assert component is None and not plan["slots"] and report["action"] == "NO_OP"
    if target := os.getenv("GEO_R1_EVIDENCE"):
        Path(target, ("before-" if before else "after-") + case + ".json").write_text(
            json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
        )


@pytest.mark.parametrize("case", ["A", "B"])
def test_wp13_blocks_when_generation_and_replay_share_the_same_fault(
    wp04, actor, monkeypatch, case
):
    from dataclasses import replace

    from geo.document_processing.exec001_claim_context import ClaimStatus
    from geo.generation import exec001_source

    original = SOURCE.read_text(encoding="utf-8").strip()
    source = (
        original.replace("## 课堂支持", "## 停办前的课堂支持", 1)
        if case == "A"
        else original.replace(
            SENTENCE, SENTENCE + "\n\n自本学期起上述服务已全部取消。", 1
        )
    )
    actual = exec001_source.classify

    def faulty(*args, **kwargs):
        claim = actual(*args, **kwargs)
        return replace(
            claim, claim_status=ClaimStatus.CURRENT, contradicting_evidence=()
        )

    monkeypatch.setattr(exec001_source, "classify", faulty)
    project, headers, article = setup(wp04, actor, "r1-independent-" + case, source)
    report, _ = decision(wp04, "r1-independent-" + case, project, headers, article)
    result = execute(wp04, "r1-independent-" + case, report, headers)
    assert result["wp13"]["deterministic_status"] == "BLOCKED"
    assert not result["wp13"]["publication_eligible"]
    assert "WP13_EXEC001_SOURCE_PROOF_INVALID" not in result["wp13"]["violation_codes"]
    expected = (
        "WP13_EXEC001_HEADING_SCOPE_LOST"
        if case == "A"
        else "WP13_EXEC001_CONTEXT_UPDATE_UNRESOLVED"
    )
    assert expected in result["wp13"]["violation_codes"]
    if target := os.getenv("GEO_R1_EVIDENCE"):
        Path(target, f"independent-{case}.json").write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )


BUSINESS = {
    "education": (
        "槐岬夜校",
        "周末班面向谁，住宿和退费怎么处理？",
        None,
        None,
        "NO_OP",
    ),
    "electronics": (
        "青棠听记器",
        "怎样使用录音功能，续航在什么条件下测得？",
        "青棠听记器连续录音时长为18小时，测试工况为室温20℃且关闭无线传输。",
        18,
        "ADJUST_ORG",
    ),
    "software": (
        "枢桥协作台",
        "哪个订阅版本的审计日志能保留多久？",
        "枢桥协作台审计保留时长为30天，统计样本为已启用归档的企业租户。",
        30,
        "NO_OP",
    ),
    "industrial": (
        "砾柚涂层台",
        "连续升温时长的负载和工况是什么？",
        None,
        None,
        "REQUEST_MISSING_FACTS",
    ),
    "enterprise": (
        "清锚驻场台",
        "当前还有周末值守和闭园后应答吗？",
        None,
        None,
        "NO_OP",
    ),
    "local": (
        "檀盐厨房",
        "周日取消预约的退款时限是哪一个？",
        "檀盐厨房撤单时限为20小时，统计样本为周日开放档的本街道家庭。",
        20,
        "HOLD_PUBLISH",
    ),
}


@pytest.mark.parametrize("case", BUSINESS)
def test_coherent_business_context(wp04, actor, reviews, case):
    from sqlalchemy import text
    from test_article_diagnosis import _confirm, _draft, _reviewed_material

    assets = Path("configs/benchmark/geo_exec001_r1_business.txt").read_text(
        encoding="utf-8"
    )
    inputs = dict(part.strip().split("\n", 1) for part in assets.split(":: ")[1:])
    source = inputs[case].strip()
    subject, query, quote, value, expected = BUSINESS[case]
    project, headers, article = setup(
        wp04, actor, "r1-business-" + case, source, entity=subject
    )
    if quote:
        material = _reviewed_material(wp04, reviews, project, article)
        fact = _confirm(
            wp04,
            reviews,
            _draft(
                wp04,
                reviews,
                project,
                material,
                source,
                quote,
                "condition_spec",
                value,
                subject=subject,
                unit="天" if case == "software" else "小时",
            ),
        )
        if case == "local":
            with wp04.db.begin() as db:
                db.execute(
                    text(
                        "UPDATE geo_core.factual_claims SET claim_status='DISPUTED' WHERE claim_id=:id"
                    ),
                    {"id": UUID(fact["claim_id"])},
                )
    report, diagnosis = decision(wp04, case, project, headers, article)
    record = {
        "source": source,
        "query": query,
        "query_mode": "RESEARCH_REFERENCE_WP10_SOURCE_ONLY",
        "expected": expected,
        "decision": report,
        "diagnosis": diagnosis,
    }
    if report["selected_strategies"]:
        record.update(execute(wp04, "r1-business-" + case, report, headers))
    else:
        plan = build(wp04, report, "r1-business-plan-" + case)
        assert plan.status_code == 201, plan.json()
        record["plan"] = plan.json()
    if target := os.getenv("GEO_R1_BUSINESS"):
        dest = Path(target)
        dest.mkdir(parents=True, exist_ok=True)
        (dest / (case + ".json")).write_text(
            json.dumps(record, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
    assert report["action"] == expected, (len(source), report["rejection_reasons"])
    if report["selected_strategies"]:
        assert record["wp13"]["deterministic_status"] == "PASS", record["wp13"]
        assert not record["wp13"]["publication_eligible"]
        if case == "electronics":
            assert set(report["selected_strategies"]) == {
                "STR_CORE_0002",
                "STR_CORE_0006",
            }
