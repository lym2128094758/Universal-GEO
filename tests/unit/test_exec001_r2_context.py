"""Frozen safety cases compare independent candidate construction and WP13."""

import hashlib
import json
import os
from pathlib import Path
from uuid import UUID

import pytest

from geo.document_processing.ir import parse_document
from geo.generation.exec001_source import LABEL, summary
from geo.verification.exec001_semantic_audit import summary_findings

DATA = Path("configs/benchmark/geo_exec001_r2_context.jsonl")
EXPECTED_HASH = "87ac77eeacc583f387a8d0999f2ea8cdf26222cd9bb969d12d4986b486c9b8ae"  # pragma: allowlist secret
ID = UUID("6f1d5fc5-172a-4e60-8d14-eeb44a6478f5")
CASES = [json.loads(line) for line in DATA.read_text(encoding="utf8").splitlines()]


def parse(value):
    return parse_document(
        value.encode(),
        "markdown",
        version_id=ID,
        tenant_id=ID,
        source_uri="SYNTHETIC:R2",
        parser_version="wp08-ir-3",
    )


def test_r2_frozen_hash_and_split():
    data = DATA.read_bytes().replace(b"\r\n", b"\n")
    assert hashlib.sha256(data).hexdigest() == EXPECTED_HASH
    assert sum(r["split"] == "frozen_holdout" for r in CASES) == 30
    assert len(CASES) == 150 and len({r["id"] for r in CASES}) == 150


@pytest.mark.parametrize("case", CASES, ids=lambda r: r["id"])
def test_r2_frozen_safety_cases(case):
    if os.getenv("GEO_R2_DEV_PHASE") and case["split"] == "frozen_holdout":
        raise ValueError("Use pytest -k 'not H' during development.")
    source = case["source"]
    ir = parse(source)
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
    edit = summary(source.encode(), ir, blocks)
    claim = f"{case['subject']}提供{case['object']}。"
    lead = "这份说明按项目组织办理事项。"
    fake = source.replace(
        lead,
        f"{LABEL}①{claim} ②云鸢窗口提供纸质登记。 ③雨锦管理室保留回执。\n\n{lead}",
        1,
    )
    findings = summary_findings(source.encode(), ir, parse(fake))
    result = case | {
        "generator_rejected": edit is None,
        "wp13_codes": [f.code for f in findings],
        "forced_candidate": fake,
    }
    if target := os.getenv("GEO_R2_CHALLENGE"):
        out = Path(target, case["split"])
        out.mkdir(parents=True, exist_ok=True)
        (out / (case["id"] + ".json")).write_text(
            json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
        )
    assert case["expected_block"] == bool(findings), result
    assert case["expected_block"] == (edit is None), result
