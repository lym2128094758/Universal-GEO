"""Tests exercise anonymous shape, ranking and selection, plus a synthetic full rebuild."""

import csv
from collections import Counter

import pytest

from scripts import geo007_controls as c


@pytest.fixture
def data():
    tables = []
    for name in ("offers", "inputs", "blocks"):
        with (c.OUT / ("controls_" + name + ".csv")).open(
            encoding="utf-8-sig", newline=""
        ) as f:
            tables.append(list(csv.DictReader(f)))
    return tables


def test_controls_are_not_observed_families(data):
    c.check()
    assert tuple(map(len, data)) == (64, 128, 576)
    assert all(x["case"].startswith("SYN_") for x in data[0])
    assert all(x["q"] in ("1", "2") for x in data[1])
    assert Counter(x["reason"] for x in data[0]) == {
        "IDENTITY": 16,
        "ALREADY_EARLY": 12,
        "PENDING_REVIEW": 36,
    }
    choices = Counter(
        tuple(x["picked"]) for x in c.build(*data)["summary.json"]["cases"]
    )
    assert choices == {
        (): 4,
        ("INLINE_LEAD", "TERM_INDEX"): 9,
        ("BLOCK_LEAD", "TERM_INDEX"): 3,
    }


def test_unranked_and_budget_loss_are_distinct(data):
    effects = c.build(*data)["effects.csv"]
    lost = [
        r
        for r in effects
        if r["eligible"] == "1" and r["claim_before"] == "1" and r["claim_after"] == "0"
    ]
    assert {(r["method"], r["q"], r["claim_state"], r["claim_rank"]) for r in lost} == {
        ("BLOCK_LEAD", "2", "UNRANKED", "UNRANKED"),
        ("BLOCK_LEAD", "2", "BUDGET", "3"),
    }
    assert all(r["anchor_before"] == r["anchor_after"] == "1" for r in lost)
    assert all(r["input_changed"] == "1" for r in lost)
    first = next(
        b
        for b in data[2]
        if (b["case"], b["ordinal"], b["q"], b["rank"])
        == ("SYN_SHARED_CLEAN_LIGHT", "1", "2", "1")
    )
    assert first["kept_tokens"] == "256" and first["block"] == "T2"


def test_name_does_not_prove_the_whole_claim(data):
    rows = [
        r
        for r in c.build(*data)["effects.csv"]
        if r["eligible"] == "1" and r["method"] == "TERM_INDEX" and r["q"] == "1"
    ]
    assert sum(x["index_visible"] == "1" for x in rows) == 6
    assert all(r["anchor_before"] == r["anchor_after"] for r in rows)
    assert (
        sum(
            r["claim_rank"] == "SPLIT"
            and r["index_visible"] == "1"
            and r["claim_after"] == "0"
            for r in rows
        )
        == 2
    )


def test_no_qualification_or_selection_for_early_controls(data):
    for row in data[0]:
        if row["depth"] == "EARLY":
            assert (
                row["eligible"] == row["selection"] == "0" and row["gain"] == "UNKNOWN"
            )


@pytest.mark.parametrize(
    ("which", "column", "value"),
    [
        (0, "case", "R123"),
        (0, "body", "B7"),
        (1, "q", "3"),
        (1, "claim", "0"),
        (1, "anchor", "0"),
        (1, "map", "C0"),
        (1, "used", "999"),
        (1, "changed", "1"),
        (2, "rank", "999"),
        (2, "start", "-1"),
        (2, "kept_tokens", "257"),
        (2, "block", "C0"),
    ],
)
def test_corrupted_link_is_rejected(data, which, column, value):
    assert data[which][0][column] != value
    data[which][0][column] = value
    with pytest.raises(ValueError):
        c.build(*data)


@pytest.mark.parametrize(
    ("column", "value"),
    [
        ("parent", c.INDEX),
        ("selection", "1"),
        ("cost", "1"),
        ("gain", "1"),
        ("body", "B0"),
        ("registered_executor", "1"),
    ],
)
def test_reject_tampered_gate_or_winner(data, column, value):
    x = next(
        r
        for r in data[0]
        if r["case"] == "SYN_OTHER_CLEAN_LIGHT" and r["method"] == "BLOCK_LEAD"
    )
    assert x[column] != value
    x[column] = value
    with pytest.raises(ValueError):
        c.build(*data)


def test_unranked_input_cannot_be_spent(data):
    b = next(x for x in data[2] if x["rank"] == "UNRANKED")
    b.update(kept_chars=b["chars"], kept_tokens=b["tokens"], kept=b["content"])
    with pytest.raises(ValueError, match="packing"):
        c.build(*data)


def test_clause_split_is_not_a_position_hit():
    parts = [
        {"block": "T0", "start": "0", "chars": "4", "rank": "1", "kept_chars": "4"},
        {"block": "T1", "start": "4", "chars": "5", "rank": "2", "kept_chars": "3"},
    ]
    assert c.span(parts, 2, 2) == ("1", 1)
    assert c.span(parts, 2, 4) == ("SPLIT", 0)
    assert c.span(parts, 4, 5) == ("2", 0)


def test_rebuild_with_existing_local_tokenizer(data):
    pytest.importorskip("tokenizers")
    from scripts.bt5_env import tokenizer_units

    try:
        tokenizer_units()
    except FileNotFoundError:
        pytest.skip("requires previously installed tokenizer")
    assert c.generate() == data
