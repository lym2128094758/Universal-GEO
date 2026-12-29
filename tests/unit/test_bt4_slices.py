from pathlib import Path

import numpy as np
import pytest
from tokenizers import Tokenizer, models, pre_tokenizers

from scripts.bt4_slices import Units, packed, sentences, span_metrics
from scripts.bt4_slices_verify import table, verify, verify_grid

ROOT = Path("research/review/core-breakthrough004")


def units():
    tok = Tokenizer(models.WordLevel({"[UNK]": 0}, unk_token="[UNK]"))
    tok.pre_tokenizer = pre_tokenizers.Whitespace()
    return Units(tok)


def test_boundaries_preserve_body_and_enforce_budget():
    u = units()
    text = "a b c d。e f g h。\n# two\ni j k"
    for kind in ("fixed", "paragraph", "heading", "semantic"):
        parts = u.chunks(text, 4, kind, {p: np.array([1.0]) for p in sentences(text)})
        assert "".join(parts) == text
        assert max(map(u.count, parts)) <= 4
    assert len(u.chunks(text, 4, "window")) > len(u.chunks(text, 4, "fixed"))


def test_competitor_does_not_count_as_target_or_proof():
    u = units()
    blocks = {"T0": "a b c", "C1": "a b d"}
    parts, used = packed(u, blocks, ["C1", "T0"], 3)
    result = span_metrics(
        u,
        blocks["T0"],
        blocks,
        parts,
        used,
        ("a b", set(), set(), [], ["a b"]),
        ["a b"],
    )
    assert result["minimal_complete"] == result["complete"] == 0
    assert result["condition_coverage"] is None and result["cross_query"] is None


def test_exact_grid_and_sign_reversal_recount():
    result = verify(ROOT)
    assert result["slicing"]["positions"] == 10950
    assert result["engines"]["positions"] == 18240
    rows = table(ROOT, "grid")
    with pytest.raises(ValueError):
        verify_grid(
            rows + [rows[0]], table(ROOT, "aggregate"), ("chunker", "budget"), 25, 400
        )
