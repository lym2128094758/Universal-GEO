"""Baseline and full-chain regression for five documented audit scenarios."""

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
CLAIM = "柏盏夜校提供教师示范、分组演练与课后作业点评。"


def audit_source(case):
    original = SOURCE.read_text(encoding="utf8").strip()
    if case in {"A", "C"}:
        heading = {"A": "停办前的课堂支持", "C": "已废止的课堂支持"}[case]
        return original.replace("## 课堂支持", "## " + heading, 1)
    events = {
        "B": "自本学期起上述服务已全部取消。",
        "D": "柏盏夜校已取消教师示范、分组演练与课后作业点评。",
        "E": "- 上述服务已经撤销。",
        "safe_other_subject": "石屿学校已取消教师示范、分组演练与课后作业点评。",
        "safe_other_service": "柏盏夜校已取消校车接驳。",
    }
    return original.replace(CLAIM, CLAIM + "\n\n" + events[case], 1)


@pytest.mark.parametrize(
    "case", ["A", "B", "C", "D", "E", "safe_other_subject", "safe_other_service"]
)
def test_r2_baseline_or_fixed_full_chain(wp04, actor, case):
    source = audit_source(case)
    project, headers, article = setup(wp04, actor, "r2-" + case, source)
    raw = source.encode()
    ir = parse_document(
        raw,
        "markdown",
        version_id=UUID(article["version_id"]),
        tenant_id=wp04.tenants[0],
        source_uri="fixture:r2",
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
    report, diagnosis = decision(wp04, "r2-" + case, project, headers, article)
    value = {
        "fixture_origin": "LOCAL_RECONSTRUCTION_FROM_USER_DESCRIPTION",
        "source": source,
        "component": component.after if component else None,
        "decision": report,
        "diagnosis": diagnosis,
    }
    if report["selected_strategies"]:
        value.update(execute(wp04, "r2-" + case, report, headers))
    else:
        response = build(wp04, report, "r2-plan-" + case)
        assert response.status_code == 201, response.json()
        value["plan"] = response.json()
        value["wp12"] = "NOT_RUN"
        value["wp13"] = "NOT_RUN"
    before = os.getenv("GEO_R2_BASELINE") == "1"
    if location := os.getenv("GEO_R2_CHAIN"):
        Path(location, ("before-" if before else "after-") + case + ".json").write_text(
            json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
    if not before:
        if case.startswith("safe"):
            assert component and value["wp13"]["deterministic_status"] == "PASS"
            assert not value["wp13"]["publication_eligible"]
        else:
            assert (
                component is None
                and report["action"] == "NO_OP"
                and not value["plan"]["slots"]
            )


@pytest.mark.parametrize("case", ["C", "D", "E"])
def test_wp13_catches_r2_shared_generation_and_replay_fault(
    wp04, actor, monkeypatch, case
):
    from dataclasses import replace

    from geo.document_processing.exec001_claim_context import ClaimStatus
    from geo.generation import exec001_source

    original_classify = exec001_source.classify

    def faulty(*args, **kwargs):
        state = original_classify(*args, **kwargs)
        return replace(
            state, claim_status=ClaimStatus.CURRENT, contradicting_evidence=()
        )

    monkeypatch.setattr(exec001_source, "classify", faulty)
    source = audit_source(case)
    project, headers, article = setup(wp04, actor, "r2-injection-" + case, source)
    d, _ = decision(wp04, "r2-injection-" + case, project, headers, article)
    result = execute(wp04, "r2-injection-" + case, d, headers)
    audit = result["wp13"]
    assert (
        audit["deterministic_status"] == "BLOCKED" and not audit["publication_eligible"]
    )
    assert "WP13_EXEC001_SOURCE_PROOF_INVALID" not in audit["violation_codes"]
    if target := os.getenv("GEO_R2_INDEPENDENT"):
        path = Path(target)
        path.mkdir(parents=True, exist_ok=True)
        (path / (case + ".json")).write_text(
            json.dumps(result | {"source": source}, ensure_ascii=False, indent=2)
            + "\n",
            encoding="utf8",
        )


CASES = [
    json.loads(line)
    for line in Path("configs/benchmark/geo_exec001_r2_business.jsonl")
    .read_text(encoding="utf8")
    .splitlines()
]


@pytest.mark.parametrize("case", CASES, ids=lambda r: r["id"])
def test_r2_business_chain(wp04, actor, reviews, case):
    from test_article_diagnosis import _confirm, _draft, _reviewed_material

    source, name, entity, quote = (case[k] for k in ("source", "id", "subject", "visa"))
    project, headers, article = setup(
        wp04, actor, "r2-business-" + name, source, entity=entity
    )
    if quote:
        material = _reviewed_material(wp04, reviews, project, article)
        _confirm(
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
                16,
                subject=entity,
                unit="小时",
            ),
        )
    report, diagnosis = decision(wp04, name, project, headers, article)
    if not report["selected_strategies"]:
        if target := os.getenv("GEO_R2_BUSINESS"):
            Path(target).mkdir(parents=True, exist_ok=True)
            Path(target, name + ".json").write_text(
                json.dumps(
                    {"source": source, "decision": report}, ensure_ascii=False, indent=2
                )
                + "\n",
                encoding="utf8",
            )
        pytest.fail(str(report["rejection_reasons"]))
    result = execute(wp04, name, report, headers)
    if target := os.getenv("GEO_R2_BUSINESS"):
        Path(target).mkdir(parents=True, exist_ok=True)
        Path(target, name + ".json").write_text(
            json.dumps(
                result | {"source": source, "decision": report, "diagnosis": diagnosis},
                ensure_ascii=False,
                indent=2,
            )
            + "\n",
            encoding="utf8",
        )
    assert sorted(p["operation_id"] for p in result["receipt"]["patches"]) == sorted(
        case["expected"]
    )
    assert result["wp13"]["deterministic_status"] == "PASS", result["wp13"]
