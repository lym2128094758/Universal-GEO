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
