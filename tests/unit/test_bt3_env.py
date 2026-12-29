"""Counterexamples for role separation, pair accounting, and literal citation checks."""

import json

import pytest

from scripts.bt3_env import pick, rivals
from scripts.bt3_env_answers import quote_checks, requests
from scripts.bt3_env_verify import paired


def test_never_use_self_or_duplicate_as_competitor():
    docs = [
        {"id": str(i), "sector": i % 2, "text": t}
        for i, t in enumerate(["正文", "正文", "同领域", "其他", "同领域", "另一篇"])
    ]
    pool = rivals(docs[0], docs, 3)
    assert list(pool.values()) == ["同领域", "其他", "另一篇"]
    assert rivals(docs[0], docs, 0) == {}
    with pytest.raises(ValueError, match="distinct"):
        rivals(docs[0], docs, 4)


def test_panel_requires_qualified_new_edit_and_matching_source():
    doc = {"id": "F010", "text": "原句。", "questions": ["问一？", "问二？"]}
    row = {
        "text": "新稿。",
        "operation": "bt3-C04",
        "rankable": True,
        "substantive": True,
        "eligible": True,
        "qualification": {"level": 3, "recommend": True},
        "gate": "PASS",
        "wp13": True,
        "proof": {"state": "AUTO_PASS"},
    }
    body = {
        "id": doc["id"],
        "original": doc["text"],
        "questions": doc["questions"],
        "candidates": [row | {"operation": "E06"}, row],
    }
    assert pick(doc, body) == row
    with pytest.raises(ValueError, match="mismatch"):
        pick(doc, body | {"questions": ["未知问题？"]})
    with pytest.raises(ValueError, match="contract"):
        pick(doc, body | {"candidates": [row | {"wp13": False}]})


def test_status_excludes_unsupported_and_wrong_source_quotes():
    snap = {
        "parts": {"1": "松园开放。", "2": "青山营业。"},
        "roles": {"1": "C1", "2": "T0001"},
    }

    def score(answer, quote, source):
        record = {
            "raw": json.dumps({"answer": answer, "quote": quote, "source": source}),
            "finish": "stop",
        }
        return quote_checks(record, snap)

    assert score("松园", "松园开放。", "1")["literal"] == 1
    assert score("松园", "松园开放。", "1")["target_quote"] == 0
    assert score("青山", "青山营业。", "1")["wrong_reference"] == 1
    assert score("不存在", "青山营业。", "2")["answer_in_target_quote"] == 0
    assert score("", "", "")["abstain"] == 1
    assert quote_checks({"raw": "{}", "finish": "length"}, snap)["parsed"] == 0


def test_answer_grid_separates_prompt_and_model_ablation():
    jobs = [
        {"query": "问题？", "snapshot": {"parts": {"1": "示例。"}}, "engine": k}
        for k in ("GE-02", "GE-04")
    ]
    assert [style for _, style, _ in requests("qwen25_15b", jobs)] == [
        "normal",
        "full",
        "normal",
    ]
    assert [style for _, style, _ in requests("qwen3_8b", jobs)] == ["normal"]


def test_pair_recount_rejects_missing_or_duplicate_arms():
    old = {
        "family": "F010",
        "role": "0",
        "setting": "GE-01",
        "arm": "original",
        "full_anchor": "1",
        "lexical": "0.1",
    }
    new = old | {"arm": "new", "full_anchor": "0", "lexical": "0.65"}
    assert paired([new, old])["lost"] == paired([new, old])["opposite_lexical"] == 1
    assert paired([new, old | {"full_anchor": ""}])["missing"] == 1
    with pytest.raises(ValueError, match="unpaired"):
        paired([new])
    with pytest.raises(ValueError, match="duplicate"):
        paired([old, new, new])
