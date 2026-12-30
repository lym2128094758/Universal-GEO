"""Synthetic composition controls, including frozen-source counterexamples."""

from collections import Counter
from dataclasses import replace
from itertools import permutations

import pytest

from geo.experiments.geo006_combination import compare, explore, recover, whole_gate
from scripts.geo006_combination import fixture, hypotheses


@pytest.fixture(scope="module")
def seam():
    c = fixture("CLOSED_SEAM")
    return c, *explore(c)


def test_enumeration_and_exact_no_additive_credit(seam):
    c, menu, tree = seam
    ids = [a.name for a in menu]
    assert set(tree) == {(), *((k,) for k in ids), *permutations(ids, 2)}
    joint = tree["A2", "A5"]
    assert (
        joint.status == "REVIEW_ONLY" and len(joint.applied) == joint.whole_checks == 2
    )
    assert sum(tree[k,].score for k in joint.path) == 2 and joint.score == 1
    assert joint.cost == 26 and joint.paragraphs == 6
    results = {x["method"]: x for x in compare(c, menu, tree)}
    assert results["EXACT_2"]["score"] == max(
        t.score for t in tree.values() if t.score is not None
    )
    assert results["EXACT_2"]["cost"] == 2
    assert results["CP_SAT_ADDITIVE"]["projected"] == 2
    assert results["CP_SAT_ADDITIVE"]["score"] == 1
    assert results["BEAM_2"]["visited"] < len(tree)
    assert all(x["score"] <= results["EXACT_2"]["score"] for x in results.values())


def test_reversible_path_and_final_gate(seam):
    c, _, tree = seam
    t = tree["A2", "A5"]
    body = recover(c.source, t.applied)
    assert body == recover(c.source, tree["A5", "A2"].applied)
    assert whole_gate(c, body)
    assert not whole_gate(c, body.replace("中山北路", "中山北路18号"))
    assert not whole_gate(c, body.replace("铁路工程", "法律"))
    with pytest.raises(ValueError):
        recover(c.source, t.applied[::-1])
    with pytest.raises(ValueError):
        recover(c.source + "!", t.applied)


def test_disjoint_sources_still_share_destination(seam):
    _, _, tree = seam
    counts = Counter(t.status for t in tree.values())
    assert counts["SOFT_CONFLICT"] == 2 and counts["OVERLAPPING_EVIDENCE"] == 6
    assert all(not t.score for t in tree.values() if t.status != "REVIEW_ONLY")
    assert len(hypotheses()) == 6


def test_forward_and_reverse_consume_different_budgets():
    c = fixture("CLOSED_BUDGET")
    _, tree = explore(c)
    forward = tree["A2", "A6"]
    assert (
        forward.paragraphs == 8 > c.paragraphs and forward.status == "COMBINED_BUDGET"
    )
    assert tree["A6", "A2"].status == "GATE:EDIT_BUDGET"
    assert len(forward.applied) == 1 and forward.score is None


def test_original_competes_and_frozen_context_stops():
    c = fixture("NEUTRAL")
    with pytest.raises(ValueError):
        explore(replace(c, frozen=((0, 1),)))
    _, tree = explore(c)
    assert tree["A5",].status == "GATE:ADJACENT_SCOPE_UNPROVEN"
    assert tree["A5",].score is None
    assert max(t.score for t in tree.values() if t.score is not None) == 0
    assert all(t.score is None or t.score == 0 for t in tree.values())


def test_full_paragraph_proof_cannot_be_replaced_by_one_named_neighbor():
    c = fixture("NAMED_SEAM")
    _, tree = explore(c)
    assert tree["A5",].status == "GATE:DOCUMENT_SCOPE_UNPROVEN"
    assert tree["A5",].score is None
