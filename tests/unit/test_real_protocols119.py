"""Verify provenance and substitution between the two offline protocols."""

import pytest

from geo.build_strategy import fingerprint
from scripts.evaluate_real119 import (
    evidence_coverage,
    fixed,
    indexed_passages,
    shown,
    version,
)


def case():
    text = "完整证据文本说明。这里是第二句。"
    edited = "完整证据文本说明。\n\n这里是第二句。"
    return {
        "source": text,
        "answer_spans": [[0, 6]],
        "runs": {
            "NO_OP": {
                "candidate": text,
                "candidate_sha256": fingerprint(text),
                "verdict": "PASS",
            },
            "QWEN_BOUNDARY": {
                "candidate": edited,
                "candidate_sha256": fingerprint(edited),
                "verdict": "PASS",
            },
            "QWEN_FULL": {"candidate": "错误", "verdict": "BLOCKED"},
        },
    }


def test_fixed_candidates_keep_same_competitors_and_single_target():
    sample = case()
    pool = {"C1": "甲竞争来源", "C2": "乙竞争来源", "C3": "丙竞争来源"}
    for seed in (119, 121):
        original, x = fixed(sample, "NO_OP", pool, seed)
        edited, y = fixed(sample, "QWEN_BOUNDARY", pool, seed)
        assert x == y
        assert set(original) == set(edited)
        assert len([k for k in original if k.startswith("T/")]) == 1
        assert {k: v for k, v in original.items() if k != "T/0"} == {
            k: v for k, v in edited.items() if k != "T/0"
        }
        assert fixed(sample, "QWEN_FULL", pool, seed) is None


def test_reindex_passages_contain_only_selected_target():
    sample = case()
    selected = version(sample, "QWEN_BOUNDARY")
    views = indexed_passages(selected, {"C1": "独立竞争材料"})
    assert sample["source"] not in views.values()
    assert set(views) == {"T/0", "T/1", "C1/0"}
    parts, used = shown(views, ["T/0", "C1/0"], 256)
    assert used > 0 and evidence_coverage(sample, parts) == 1
    assert evidence_coverage(sample, [("C1/0", sample["source"])]) == 0
    sample["runs"]["QWEN_BOUNDARY"]["candidate"] = "不同版本"
    with pytest.raises(ValueError, match="hash"):
        version(sample, "QWEN_BOUNDARY")
