"""Falsify transfer claims by corrupting a single lineage edge at a time."""

from collections import Counter

import pytest

from scripts import geo007_transfer_check as t
from scripts.geo007_transfer import moved


@pytest.fixture
def evidence():
    return [
        t.rows(t.OUT / ("transfer_" + name + ".csv")) for name in ("slots", "blocks")
    ]


def test_recount_and_stage_losses(evidence):
    t.check()
    tables = t.build(*evidence)
    pairs = tables["pairs.csv"]
    assert len(evidence[0]) == 63 and len(evidence[1]) == 283 and len(pairs) == 36
    assert Counter((r["before"], r["after"]) for r in pairs) == {
        ("FULL", "OUT"): 24,
        ("OUT", "OUT"): 9,
        ("FULL", "FULL"): 3,
    }
    assert all(r["source_map_same"] == r["ranked_same"] == "0" for r in pairs)
    assert {r["family"] for r in pairs if r["prompt_same"] == "1"} == {"R083", "R125"}
    assert sum(r["anchor_before"] != "UNKNOWN" for r in pairs) == 19
    assert all(r["anchor_before"] == r["anchor_after"] for r in pairs)
    q3 = [r for r in pairs if r["question"] == "3"]
    assert sum(int(r["request_same"]) for r in q3) == 3
    assert sum(r["answer_same"] == "1" and r["request_same"] == "0" for r in q3) == 4
    assert sum(r["raw_same"] == "1" and r["request_same"] == "0" for r in q3) == 2
    assert all(
        r["reference_visible_before"] == r["reference_visible_after"] == "1" for r in q3
    )
    assert {r["family"]: r["strict_delta"] for r in q3 if r["strict_delta"] != "0"} == {
        "R016": "1",
        "R118": "-1",
    }


def test_summary_is_literal_two_sentence_move_not_generation(evidence):
    s = "甲校在西城。乙校在西村。丙校设有食堂。"
    y = "乙校在西村。丙校设有食堂。"
    assert moved(s, y + "\n\n甲校在西城。", "structured_summary") == (6, len(s))
    x = next(r for r in evidence[0] if r["method"] == "structured_summary")
    assert int(x["move_end"]) - int(x["move_start"]) == 44 and x["charged"] == "28"


@pytest.mark.parametrize(
    "bad",
    [
        "乙校在西村。\n\n甲校在西城。乙校在西村。",
        "乙校在南村。\n\n甲校在西城。",
        "乙校在西村。\n甲校在西城。",
        "甲校在西城。\n\n乙校在西村。",
    ],
)
def test_move_refuses_copy_rewrite_or_unchanged_prefix(bad):
    with pytest.raises(ValueError):
        moved("甲校在西城。乙校在西村。", bad, "conclusion_lead")


def test_projection_ignores_rival_and_inserted_newlines():
    blocks = [
        {"chunk": "C0", "start": "NA", "kept_chars": 10},
        {"chunk": "T0", "start": 0, "kept_chars": 4},
        {"chunk": "T2", "start": 5, "kept_chars": 3},
    ]
    assert t.observed_positions(blocks, 10, 4, 7) == {4, 5, 6, 0, 1, 2}
    assert t.observed_positions(blocks[:1], 10, 4, 7) == set()


def test_visible_intersection_can_be_partial_across_two_blocks():
    blocks = [
        {"chunk": "T1", "start": 4, "chars": 4, "kept_chars": 1, "rank": "1"},
        {"chunk": "C0", "start": "NA", "chars": 9, "kept_chars": 9, "rank": "2"},
        {"chunk": "T0", "start": 0, "chars": 4, "kept_chars": 0, "rank": "3"},
    ]
    assert t.classify(blocks, 2, 7) == ("1|3", 1, "PART")
    with pytest.raises(ValueError, match="unbound"):
        t.classify(blocks[:-1], 2, 7)


@pytest.mark.parametrize(
    ("table", "column", "value"),
    [
        (0, "answer", "A99"),
        (0, "quote", "U8"),
        (0, "scope", "OBSERVED_006"),
        (0, "source_map", "S1=C0"),
        (0, "body", "B123"),
        (0, "used", "255"),
        (0, "move_end", "5"),
        (1, "rank", "99"),
        (1, "kept_tokens", "257"),
        (1, "kept_chars", "0"),
        (1, "start", "-1"),
        (1, "chunk", "C0"),
    ],
)
def test_reject_unbound_or_cross_scope_trace(evidence, table, column, value):
    evidence[table][0][column] = value
    with pytest.raises(ValueError):
        t.build(*evidence)


@pytest.mark.parametrize("table", [0, 1])
@pytest.mark.parametrize("version", ["drop", "repeat"])
def test_incomplete_or_duplicate_slot_and_rank(evidence, table, version):
    x = evidence[table]
    if version == "drop":
        x.pop(0)
    else:
        x.append(x[0])
    with pytest.raises(ValueError):
        t.build(*evidence)


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("raw_response", "W17"),
        ("quote", "U23"),
        ("resolved_chunk", "T0"),
        ("prompt", "M17"),
        ("observation", "O24"),
    ],
)
def test_reused_request_does_not_authorize_copying_source_or_changing_reply(
    evidence, field, value
):
    edit = next(
        r
        for r in evidence[0]
        if (r["family"], r["ordinal"], r["question"]) == ("R125", "2", "3")
    )
    edit[field] = value
    with pytest.raises(ValueError):
        t.build(*evidence)


def test_same_length_rival_swap_is_rejected(evidence):
    b = next(
        x
        for x in evidence[1]
        if (x["family"], x["ordinal"], x["question"], x["chunk"])
        == ("R016", "2", "1", "C0")
    )
    b["content"] = "X999"
    with pytest.raises(ValueError, match="competitor substitution"):
        t.build(*evidence)
