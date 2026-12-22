import json
from dataclasses import replace
from uuid import UUID

import pytest

from geo.benchmark.sem002_corpus import ASSET, corpus
from geo.document_processing.ir import parse_document
from geo.experiments.sentence_evidence import Support, assess, extract
from geo.experiments.source_preview_sem002 import (
    conclusion_and_duplicates,
    qa_layout,
    restore,
    structure,
)
from geo.verification.fact_gate import compare


def make(text):
    raw = text.encode()
    ir = parse_document(
        raw,
        "markdown",
        version_id=UUID(int=20),
        tenant_id=UUID(int=2),
        source_uri="synthetic",
        parser_version="wp08-ir-3",
    )
    return raw, ir, extract(raw, ir)


def test_locked_benchmark_families_and_authoring_independence():
    meta, cases = corpus()
    assert len(cases) == 120
    assert meta["sha256"] == json.loads(
        ASSET.with_suffix(".lock.json").read_text(encoding="utf8")
    )["sha256"].replace(" ", "")
    for key in ("family", "template_family"):
        assert not {c[key] for c in cases if c["split"] == "development"} & {
            c[key] for c in cases if c["split"] == "holdout"
        }


def test_bound_numeric_subject_refusal_authority_and_exact_spans():
    raw, ir, evidence = make(
        "# 条款\n\n甲场服务价格为300元，乙场服务价格为400元。甲场服务不含住宿。\n\n它暂时停止受理。\n"
    )
    for e in evidence:
        assert raw[e.byte_start : e.byte_end].decode() == e.text
        assert e.fact_authorization == "NOT_APPROVED" and e.truth_status == "UNVERIFIED"
    blocks = [b.block_id for b in ir.blocks]
    assert assess("甲场服务价格是多少？", evidence, blocks).status == Support.SUPPORTED
    assert (
        assess("甲场服务价格是400元吗？", evidence, blocks).status
        == Support.CONTRADICTED
    )
    assert assess("它何时停止受理？", evidence, blocks).status == Support.UNKNOWN
    assert (
        assess("甲场服务价格及退款政策是什么？", evidence, blocks).status
        == Support.PARTIAL_SUPPORT
    )
    assert assess("甲场服务包含住宿吗？", evidence, blocks).status == Support.SUPPORTED
    assert any(e.negated and e.predicate == "住宿" for e in evidence)
    with pytest.raises(ValueError, match="retained"):
        extract(raw + b"!", ir)


def test_research_preview_enforces_scope_budget_and_exact_restore():
    raw, ir, evidence = make(
        "# 场地资料\n\n适合以下人员：仅限通过签到的学生；由导师陪同且经过安全培训的学员。\n"
    )
    blocks = [b.block_id for b in ir.blocks if b.block_type == "PARAGRAPH"]
    result = assess("适合哪些人群？", evidence, blocks)
    edit = structure(raw, ir, result, evidence, frozen=frozenset(), max_inserted=16)
    assert edit and restore(edit) == raw and edit.wp13_component == "PASSED"
    assert (
        structure(
            raw,
            ir,
            result,
            evidence,
            frozen=frozenset(map(str, blocks)),
            max_inserted=16,
        )
        is None
    )
    assert (
        structure(raw, ir, result, evidence, frozen=frozenset(), max_inserted=0) is None
    )
    with pytest.raises(ValueError, match="changed"):
        restore(replace(edit, candidate=edit.candidate + b"!"))


def test_qa_and_conclusions_preserve_claims():
    raw, ir, _ = make("# 办理\n\n问：何时取件？答：仅限工作日下午。\n")
    b = next(b for b in ir.blocks if b.block_type == "PARAGRAPH")
    patch = qa_layout(raw, ir, b.block_id, frozen=frozenset(), max_inserted=4)
    assert patch and restore(patch) == raw
    summary = conclusion_and_duplicates("先确认资料完整。结论：可以办理。")
    assert len(summary["conclusion_variant"]) == 1
    assert summary["non_repeating_summary"] == "NEEDS_SEMANTIC_REVIEW"


@pytest.mark.parametrize(
    ("old", "new"),
    [
        ("甲机构价格为300元。", "乙机构价格为300元。"),
        ("甲机构价格为300元。", "甲机构价格为350元。"),
        ("甲机构仅限技师参加。", "甲机构限技师参加。"),
        ("服务包含住宿。", "服务不含住宿。"),
        ("活动2026年开放。", "活动2027年开放。"),
        ("仅统计面授学员，费用为300元。", "费用为300元。"),
    ],
)
def test_wp13_mutation_counterexamples(old, new):
    assert any(x.severity == "BLOCKED" for x in compare(old, new, "sem002-test"))
