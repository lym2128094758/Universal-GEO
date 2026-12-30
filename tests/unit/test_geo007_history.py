"""Recount anonymous tables and reject wrong-source and wrong-generation joins."""

from copy import deepcopy

import pytest

from geo.studio.bt5_gateway import fingerprint
from scripts import geo007_history_check as h
from scripts.geo007_history import require_binding


@pytest.fixture
def evidence():
    return [
        h.rows(h.OUT / ("history_" + n + ".csv"))
        for n in ("observations", "r125", "chunks")
    ]


def test_public_recount_and_disjoint_estimands(evidence):
    h.check()
    data = h.build(*evidence)
    joined = data["joined.csv"]
    assert len(joined) == len(h.index(joined, "family", "arm_id")) == 640
    summary = data["summary.json"]
    assert len(data["removed.csv"]) == 15
    for a in "ABCD":
        r = summary["selection"][a]
        assert r["eligible"] == ([12, 12] if a in "AB" else [27, 12])
        assert r["strict"]["bounds"] == [31, 34]
        assert r["strict"]["observed"] == 157
        assert r["strict"]["linked_net_bounds"] == [0, 0]
    pair = data["pairs.csv"]
    assert {r["family"]: r["strict"] for r in pair if r["strict"] != "0"} == {
        "R016": "1",
        "R118": "-1",
    }
    assert {r["family"] for r in pair if int(r["selected_edits"])} == {"R125"}
    assert {r["family"] for r in joined if int(r["changed"])} == {"R125"}
    z = summary["diagnostic"]
    assert (z["slots"], z["requests"], z["families"], z["local_attempts_006"]) == (
        21,
        18,
        9,
        9,
    )
    assert z["cross_parent_distinct_inputs"] == ["R019"]
    assert z["metrics"]["source_target"]["observed"] == 7
    assert z["metrics"]["citation_located"]["mean"] == "1/6"
    assert (
        z["body_changed_request_same"],
        z["request_changed_answer_same"],
        z["answer_match_strict_failure_slots"],
    ) == (3, 4, 3)


def test_r125_same_content_still_has_per_draft_source_map(evidence):
    obs, stages, trace = evidence
    x = [r for r in obs if r["family"] == "R125"]
    assert (
        len({r["body_id"] for r in x}) == len({r["ranked_texts"] for r in stages}) == 3
    )
    assert {r["source_map"] for r in x} == {"S1=T0", "S1=T2"}
    for name in ("top_class", "packed", "prompt", "decoding", "request", "observation"):
        assert len({r[name] for r in stages}) == 1
    assert {r["rank"] for r in trace if r["packed_chars"] != "0"} == {"1"}
    assert {r["rank"] for r in trace if r["chunk"] == "T0" and r["ordinal"] != "7"} == {
        "4"
    }


@pytest.mark.parametrize(
    ("table", "field", "bad"),
    [
        (0, "config", "same-prompt-different-parser"),
        (0, "body_id", "B999"),
        (0, "source_map", "S1=C0"),
        (0, "request", "Q1"),
        (0, "observation", "O1"),
        (0, "strict", "1"),
        (1, "decoding", "D9"),
        (1, "prompt", "M9"),
        (1, "source_map", "S1=T2"),
        (2, "packed_tokens", "255"),
        (2, "draft_start", "1"),
    ],
)
def test_wrong_observation_or_transfer_stage(evidence, table, field, bad):
    evidence[table][0][field] = bad
    with pytest.raises(ValueError):
        h.build(*evidence)


@pytest.mark.parametrize(
    "table",
    [
        "outcomes",
        "rechecked",
        "decisions",
        "guard",
        "paired",
        "paired_requests",
        "paired_deltas",
    ],
)
@pytest.mark.parametrize("damage", ["duplicate", "missing"])
def test_bad_key_sets(monkeypatch, evidence, table, damage):
    read = h.rows

    def changed(p):
        items = read(p)
        if p == h.R2 / (table + ".csv"):
            return items[:-1] if damage == "missing" else [*items, items[0]]
        return items

    monkeypatch.setattr(h, "rows", changed)
    with pytest.raises(ValueError):
        h.build(*evidence)


@pytest.mark.parametrize("table", ["outcomes", "rechecked", "guard"])
def test_eligibility_version_mixup(monkeypatch, evidence, table):
    read = h.rows

    def changed(p):
        items = read(p)
        if p == h.R2 / (table + ".csv"):
            if table == "guard":
                items[0]["rule"] = "geo006-1"
            else:
                row = next(
                    x for x in items if x["family"] == "R125" and x["arm_id"] == "C"
                )
                row["eligible"] = "3" if table == "rechecked" else "2"
        return items

    monkeypatch.setattr(h, "rows", changed)
    with pytest.raises(ValueError):
        h.build(*evidence)


def test_repeated_material_does_not_create_an_independent_observation(evidence):
    orig = next(
        x for x in evidence[0] if x["family"] == "R125" and x["method"] == "ORIGINAL"
    )
    edit = next(
        x for x in evidence[0] if x["family"] == "R125" and x["method"] != "ORIGINAL"
    )
    assert orig["request"] == edit["request"]
    edit["observation"] = "O9999"
    with pytest.raises(ValueError, match="observation collision"):
        h.build(*evidence)


def test_same_text_wrong_source_and_version_fail_even_if_locally_rekeyed():
    prompt = "synthetic input"
    spec = {"version": "frozen", "input": fingerprint(prompt), "params": {"seed": 1}}
    expected = {
        "family": "synthetic",
        "ordinal": 0,
        "body": "article",
        "prompt": prompt,
        "parts": {"S1": "same", "S2": "same"},
        "labels": {"S1": "T0", "S2": "C0"},
        "spec": spec,
        "key": fingerprint(spec),
        "response": {"status": "incomplete"},
    }
    require_binding(expected, deepcopy(expected))
    wrong = deepcopy(expected)
    wrong["labels"] = {"S1": "C0", "S2": "T0"}
    with pytest.raises(ValueError, match="labels"):
        require_binding(wrong, expected)
    wrong = deepcopy(expected)
    wrong["spec"]["version"] = "new"
    wrong["key"] = fingerprint(wrong["spec"])
    with pytest.raises(ValueError, match="spec"):
        require_binding(wrong, expected)
    wrong = deepcopy(expected)
    wrong["parts"] = dict(reversed(list(wrong["parts"].items())))
    with pytest.raises(ValueError, match="ordered mapping"):
        require_binding(wrong, expected)
