"""Frozen ranking, public selection and strictly visible evidence contracts."""

from dataclasses import replace
from random import Random

import pytest

from geo.experiments import geo007_short as short
from scripts import geo007_select as choose


def offer(i, **values):
    return {
        "family": "R001",
        "eligible": 1,
        "generated": 1,
        "bound": 1,
        "replayed": 1,
        "route": "RESEARCH",
        "reason": "PENDING_REVIEW",
        "parent": short.LEAD,
        "method": "BLOCK_LEAD",
        "ordinal": i,
        "body": "B" + str(i),
        "old_eligible": 0,
        "cost": 20,
        "budget": 40,
        "paragraphs": 3,
        "gain": 0,
        "changed_inputs": 1,
        "coverage": 1,
        "registered_executor": 0,
        **values,
    }


def index(i, **kwargs):
    return offer(i, parent=short.INDEX, method="TERM_INDEX", **kwargs)


def control():
    return offer(
        0,
        parent="STR_CORE_0018",
        method="ORIGINAL",
        route="CONTROL",
        reason="IDENTITY",
        bound=0,
        generated=0,
        cost=0,
        eligible=0,
    )


@pytest.mark.parametrize("n", [0, 1, 19, 20, 21, 60, 160])
def test_sample_precommitted_no_padding(n):
    ids = list(choose.IDS[:n])
    expected = sorted(Random(7120719).sample(ids, 20)) if n > 20 else ids
    assert choose.draw(reversed(ids)) == expected
    assert choose.draw(ids) == expected


@pytest.mark.parametrize("keys", [["R001", "R001"], ["R000"], ["R161"]])
def test_invalid_sampling_frame(keys):
    with pytest.raises(ValueError):
        choose.draw(keys)


def test_rule_and_question_pins():
    pinned = choose.pins()
    assert len(pinned) == len(choose.RULES) == len(set(choose.RULES))
    assert all(len(value) == 32 for value in pinned.values())
    assert choose.read(choose.PROTOCOL)["questions"] == [1, 2]


def test_order_uses_gain_first_then_input_coverage_cost_parent_and_ordinal():
    ranked = [
        offer(6, gain=1, cost=40),
        offer(4, changed_inputs=2),
        offer(3, coverage=2),
        offer(5, cost=15),
        offer(1),
        offer(2),
        index(7),
    ]
    permuted = ranked[4:] + ranked[:4]
    assert sorted(permuted, key=choose.rank_key) == ranked
    assert choose.pick(ranked) == [ranked[0], ranked[-1]]
    assert choose.pick([offer(1), offer(2, method="INLINE_LEAD", cost=18)]) == [
        offer(2, method="INLINE_LEAD", cost=18)
    ]


def test_same_body_not_double_counted_and_cost_is_not_a_quota():
    same = index(2, body="B1")
    assert choose.pick([offer(1), same]) == [offer(1)]
    assert choose.pick([offer(1), same, index(3, cost=21)]) == [
        offer(1),
        index(3, cost=21),
    ]
    assert choose.pick([control()]) == []


@pytest.mark.parametrize(
    "change",
    [
        {"method": "ORIGINAL"},
        {"route": "CONTROL"},
        {"reason": "PRIOR_BLOCK"},
        {"route": "RECHECK"},
        {"parent": short.SUMMARY},
        {"body": "B0"},
        {"body": "UNKNOWN"},
        {"cost": 0},
        {"cost": 41},
        {"budget": 121},
        {"paragraphs": 7},
        {"bound": 0},
        {"generated": 0},
        {"replayed": 0},
        {"gain": 3},
        {"eligible": -1},
        {"old_eligible": 1},
    ],
)
def test_all_eligible_rows_are_checked_even_past_the_two_picks(change):
    with pytest.raises(ValueError):
        choose.pick([offer(1, gain=2), index(2, gain=2), offer(3, **change)])


def test_full_panel_empty_pair_partial_and_repeated_ordinal():
    controls = [dict(control(), family=k) for k in choose.IDS]
    table = [
        controls[0],
        offer(1),
        index(2),
        controls[1],
        dict(offer(1), family="R002"),
        *controls[2:],
    ]
    result, sample = choose.decisions(table)
    assert len(result) == 160 and sample == ["R001"]
    assert result[0]["lead"] == 1 and result[0]["index"] == 2
    assert result[1]["status"] == "NO_CROSS_PARENT_PAIR"
    assert all(r["status"] == "NO_QUALIFIED_EDIT" for r in result[2:])
    with pytest.raises(ValueError):
        choose.decisions(table + [index(2)])
    with pytest.raises(ValueError):
        choose.decisions(table[:-1])


def test_pins_never_overwrite_even_when_restarted(tmp_path):
    dest = tmp_path / "checkpoint.json"
    choose.emit_json(dest, {"slots": 0})
    choose.emit_json(dest, {"slots": 0})
    with pytest.raises(ValueError):
        choose.emit_json(dest, {"slots": 3})
    assert choose.read(dest) == {"slots": 0}


def test_missing_public_inputs_do_not_get_regenerated(tmp_path, monkeypatch):
    monkeypatch.setattr(choose, "OUT", tmp_path)
    with pytest.raises(ValueError, match="missing frozen"):
        choose.validate()
    assert not list(tmp_path.iterdir())


def test_question_scope_cannot_be_extended():
    source = (
        "".join(f"春山{chr(0x4F30 + i)}学院位于东风市。" for i in range(26))
        + "景石学院位于东风市的南部城区。白石公园位于朝霞镇北侧的绿色山谷。"
    )
    x = {
        "id": "unit",
        "text": source,
        "questions": ["白石公园位于哪里？", "景石学院位于哪里？"],
    }
    v = short.Visible.from_panel(x, authorized=True)
    assert not hasattr(v, "id")
    for q in (v.questions + ("third",), ("", "x"), ("dup", "dup")):
        with pytest.raises(PermissionError):
            replace(v, questions=q, question_version=short.fingerprint(q)).context()
    with pytest.raises(ValueError):
        short.Visible.from_panel(dict(x, held_score=1), authorized=True)


def test_no_complete_statement_stops_at_plan_gate():
    with pytest.raises(PermissionError, match="scope veto"):
        short.Visible.from_panel(
            {
                "text": "花溪市！《星河之旅》！",
                "id": "unit",
                "questions": ["《星河之旅》是什么？", "花溪市在哪里？"],
            },
            authorized=True,
        )


def test_visible_veto_handles_unknown_without_inventing_a_gain():
    unknown = {"bound": 0, "gain": "UNKNOWN", "index_bm25_drop": "UNKNOWN"}
    drop = {
        "bound": 1,
        "gain": 0,
        "anchor_pre": 1,
        "anchor_post": 0,
        "index_bm25_drop": 1,
    }
    assert not short.visible_reasons(short.INDEX, [unknown, unknown])
    assert short.visible_reasons(short.INDEX, [unknown, drop]) == [
        "VISIBLE_EVIDENCE_LOSS",
        "INDEX_RETRIEVAL_LOSS",
    ]
    assert short.visible_reasons(short.LEAD, [unknown, dict(drop, gain=-1)]) == [
        "VISIBLE_EVIDENCE_LOSS"
    ]


def test_no_gap_and_no_assertion_are_distinct_from_blocked_scope():
    assert choose.stage([], short.LEAD, "PLAN_STOP") == "PLAN_STOP"
    assert choose.stage([], short.LEAD, "OPEN") == "NO_ALIGNED_STATEMENT"
    assert choose.stage([], short.INDEX, "OPEN") == "NO_LITERAL_NAME_GAP"
    assert (
        choose.stage([offer(1, eligible=0, gain="UNKNOWN")], short.LEAD, "OPEN")
        == "PROOF_OR_GATE"
    )
    assert choose.stage([index(2, eligible=0)], short.INDEX, "OPEN") == "VISIBLE_VETO"
    assert choose.stage([offer(3)], short.LEAD, "OPEN") == "QUALIFIED"
