import csv

import pytest
from tokenizers import Tokenizer, models, pre_tokenizers

from scripts.bt4_slices import Units
from scripts.bt5_env import metrics, pack_ge02_context, settings, summarize
from scripts.bt5_env_audit import classify, mismatch
from scripts.bt5_env_verify import row_metrics


def test_packing_budget_and_robustness():
    tok = Tokenizer(models.WordLevel({"[UNK]": 0}, unk_token="[UNK]"))
    tok.pre_tokenizer = pre_tokenizers.Whitespace()
    units = Units(tok)
    result = pack_ge02_context(
        "alpha beta gamma delta",
        "alpha",
        ["alpha one"],
        units=units,
        budget=2,
        order="competitor_first",
    )
    assert result["used"] == 2
    assert result["parts"] == {"C0": "alpha one"}
    with pytest.raises(ValueError):
        pack_ge02_context("alpha", "alpha", "abc", units=units)
    with pytest.raises(ValueError):
        pack_ge02_context("alpha", "alpha", units=units, budget=0)


def test_source_order_is_frozen_from_original():
    trial = {
        name: rank
        for name, _, rank in settings(
            "GE-01", "q", {"T0": "foo", "T1": "bar"}, {"C0": "qux"}, None, None, True
        )
    }
    assert trial["fixed_source"] == trial["ranked"] == ["T0", "T1", "C0"]
    updated = {
        name: rank
        for name, _, rank in settings(
            "GE-01",
            "q",
            {"T0": "foo", "T1": "bar"},
            {"C0": "qux"},
            None,
            ["C0", "T3"],
            True,
        )
    }
    assert updated["fixed_source"] == ["C0", "T0", "T1"]


def test_boundary_missing_and_deleted_are_distinct():
    blocks = {"T0": "alpha", "T1": "beta", "C0": "alphabeta"}
    m = metrics(
        blocks,
        ["C0", "T1", "T0"],
        [("C0", "alphabeta")],
        "beta",
        ["alphabeta"],
        "alphabeta",
    )
    assert m["minimal_fracture"] == 1 and m["minimal_absent"] == m["complete"] == 0
    assert m["rr"] == 0.5 and m["recall3"] == 1 and m["top_mask"] == 2
    record = {k: str(v) if v is not None else "" for k, v in m.items()}
    assert row_metrics(record)["ndcg3"] == m["ndcg3"]
    with pytest.raises(ValueError):
        row_metrics(record | {"top_mask": "1"})
    deleted = metrics(blocks, ["C0"], [], "beta", ["gone"], "alphabeta")
    assert deleted["minimal_absent"] == 1 and deleted["minimal_fracture"] is None


def test_group_compares_edits_with_matching_baseline():
    m = metrics({"T0": "answer"}, ["T0"], [("T0", "answer")], "answer", [], "answer")
    original = m | {"family": "F", "role": 0, "scenario": "two", "mechanism": "noop"}
    other = original | {"role": 1, "complete": 0}
    result = summarize(
        [
            original,
            other,
            original | {"mechanism": "move", "complete": 0},
            other | {"mechanism": "move", "complete": 1},
        ],
        ("scenario",),
    )[0]
    assert result["win"] == result["loss"] == 1 and result["tie"] == 0
    assert result["minimal_n"] == 0 and result["minimal_mean"] is None


def test_receipts_separate_truncation_from_format_failures():
    item = {
        "raw": "{",
        "finish": "length",
        "usage": {"completion_tokens": 180},
        "limit": 180,
    }
    assert classify(item) == ("OUTPUT_TOKEN_LIMIT", False)
    assert classify(item | {"finish": "stop"}) == ("JSON_INVALID", False)
    assert classify(item | {"finish": "stop", "raw": "{}"}) == ("FORMAT_INVALID", False)
    assert classify(
        item | {"finish": "stop", "raw": '{"source":"","answer":"","quote":""}'}
    ) == ("COMPLETE", True)


def test_mismatch_counts_changed_arms_only(tmp_path):
    with (tmp_path / "gain-observations.csv").open("w", newline="") as f:
        csv.writer(f).writerows(
            [
                ["family", "role", "edit", "eligible", "adopted", "visible_mean"],
                ["F1", 0, 0, 1, 0, 0.5],
                ["F1", 0, 1, 1, 1, 0.3],
                ["F1", 0, 1, 1, 1, 0.5],
                ["F1", 0, 1, 1, 0, 1.0],
                ["F1", 0, 1, 0, 1, 1.0],
            ]
        )
    assert mismatch(tmp_path) == {
        "pairs": 3,
        "changed": 2,
        "win": 2,
        "tie": 1,
        "opposite": 1,
        "proxy_ties": 1,
    }
