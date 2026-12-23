"""Prospectively frozen scenarios for independent context decisions."""

import hashlib
import json
import os
from pathlib import Path

import pytest
from test_exec001_r2_context import parse

from geo.generation.exec001_source import LABEL, summary
from geo.verification.exec001_semantic_audit import summary_findings

DATA = Path("configs/benchmark/geo_exec001_r3_context.jsonl")
CASES = [json.loads(line) for line in DATA.read_text(encoding="utf-8").splitlines()]
LEAD = "以下事项由运营团队按当前安排登记。"


def test_r3_labels_are_frozen_and_groups_do_not_overlap():
    assert (
        hashlib.sha256(DATA.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        == (
            "290bdea38ce80f3c57ca8c9a8e1eceee8b8752452a20feedfa66c3301d0bc9f1"  # pragma: allowlist secret
        )
    )
    assert len(CASES) == 34
    assert {r["owner"] for r in CASES if r["split"] != "N"}.isdisjoint(
        {r["owner"] for r in CASES if r["split"] == "N"}
    )


@pytest.mark.parametrize("case", CASES, ids=lambda r: r["id"])
def test_r3_scope_and_availability(case):
    owner = case["owner"]
    claim = f"{owner}提供{case['objects']}。"
    second = "晴禾窗口提供纸质登记。"
    third = "唯声管理室保留签字回执。"
    notice = case["notice"] if case["split"] == "D" else f"> {case['notice']}"
    if case["split"] == "N":
        notice = f"- {case['notice']}"
    source = (
        f"# {owner}当期安排\n\n{LEAD}\n\n## {case['section']}\n\n{claim}\n\n"
        f"{notice}\n\n## 手续\n\n{second}\n\n## 归档\n\n{third}\n"
    )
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
    forced = source.replace(LEAD, f"{LABEL}①{claim} ②{second} ③{third}\n\n{LEAD}", 1)
    findings = summary_findings(source.encode(), ir, parse(forced))
    value = case | {
        "source": source,
        "admitted": edit is not None,
        "findings": [f.code for f in findings],
    }
    if location := os.getenv("GEO_R3_RESULTS"):
        Path(location, f"{case['id']}.json").write_text(
            json.dumps(value, ensure_ascii=False), encoding="utf-8"
        )
    assert bool(findings) == case["risky"], value
    assert (edit is None) == case["risky"], value
