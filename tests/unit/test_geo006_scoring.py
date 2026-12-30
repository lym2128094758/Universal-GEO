"""Negative controls for visible-only GE-02 shadow scores."""

import json
from dataclasses import replace

import pytest

from geo.application.unified_competition import (
    Context,
    compile_candidate,
    score_candidates,
)
from geo.experiments.geo006_scoring import score, score_pair, visible_rivals
from scripts.geo001_shadow import fixture

QUESTIONS = ("青枫公园的周末票价是多少？", "澄海学校开设什么专业？")
PRICE = "青枫公园的周末票价是18元。"
NOTE = "仅限持证居民，其他访客不得使用。"
SCHOOL = "澄海学校开设海洋工程专业。"


@pytest.mark.parametrize("seam", ["\n", "\n\n", "\n\n\n"])
def test_round1_whitespace_loses_even_with_a_new_boundary(seam):
    c = Context(PRICE + NOTE + SCHOOL, QUESTIONS)
    assert score_candidates(c, PRICE + NOTE + seam + SCHOOL, len(seam)) == -len(seam)


def test_frozen_ge02_can_see_evidence_after_paragraph_break():
    prefix = "甲" * 244 + "。"
    c = Context(prefix + PRICE + NOTE + SCHOOL, QUESTIONS)
    new = prefix + "\n\n" + PRICE + NOTE + SCHOOL
    r = score_pair(c, new, 2)
    assert r["S0"] == -2 and r["S1"] == 1 and r["S2"] > 0 and r["S3"] == 1
    assert r["S4"] == 0 and r["S5"] < 0 and r["score"] == 1
    first, second = r["questions"]
    assert first["sentences"] == 2 and first["before"]["split"] == 1
    assert first["before"]["visible"] == 0 and first["after"]["visible"] == 1
    assert first["after"]["rank"] == 1 and second["delta"] == 0
    assert all(q[s]["used"] <= 256 for q in r["questions"] for s in ("before", "after"))
    assert r == score_pair(c, new, 2)
    anonymous = json.dumps(r, ensure_ascii=False)
    assert not any(a in anonymous for a in (PRICE, SCHOOL, *QUESTIONS))
    back = score_pair(Context(new, QUESTIONS), c.source, 2)
    assert back["score"] < 0


@pytest.mark.parametrize(
    "proposal",
    [
        PRICE + "\n\n" + NOTE + SCHOOL,
        "## 西园周末票价\n" + PRICE + NOTE + SCHOOL,
        PRICE + NOTE + SCHOOL + "青枫公园票价青枫公园票价。",
        PRICE + NOTE + SCHOOL + PRICE,
        PRICE.replace("18元", "18\n元") + NOTE + SCHOOL,
        PRICE.replace("周末", "") + NOTE + SCHOOL,
        PRICE + NOTE.replace("不得", "可以") + SCHOOL,
        PRICE + NOTE + SCHOOL + "来源：西园公示。",
        PRICE.replace("18元", "18美元") + NOTE + SCHOOL,
    ],
)
def test_no_credit_for_broken_bindings_or_stuffing(proposal):
    r = score_pair(Context(PRICE + NOTE + SCHOOL, QUESTIONS), proposal, 4)
    assert r["score"] < 0


def test_noop_when_no_visible_change_and_no_gain_for_better_rank_alone():
    c = Context(PRICE + NOTE + SCHOOL, QUESTIONS)
    assert score_pair(c, c.source, 0)["score"] == 0
    r = score_pair(c, PRICE + NOTE + "\n\n" + SCHOOL, 2)
    assert r["score"] == 0 and r["reason"] == "NO_GAIN"


def test_improved_first_question_does_not_pay_for_harm_to_second():
    prefix = "甲" * 224 + "。"
    c = Context(prefix + SCHOOL + PRICE + NOTE, QUESTIONS)
    r = score_pair(c, PRICE + NOTE + prefix + SCHOOL, 2 * len(PRICE + NOTE))
    assert [x["delta"] for x in r["questions"]] == [1, -1]
    assert r["S3"] == 0 and r["S4"] == -1 and r["reason"] == "QUESTION_HARM"


def test_missing_evidence_ambiguity_and_third_question_refused():
    source = PRICE + NOTE + SCHOOL
    for body in (SCHOOL, PRICE + PRICE + SCHOOL):
        r = score_pair(Context(body, QUESTIONS), body + "\n", 1)
        assert r["score"] is r["S1"] is r["S2"] is r["S3"] is r["S4"] is None
        assert r["questions"][0]["status"] == "UNKNOWN"
    with pytest.raises(ValueError):
        score_pair(Context(source, (*QUESTIONS, "extra")), source, 0)


def test_rival_identity_order_and_source():
    c = Context(PRICE + NOTE + SCHOOL, QUESTIONS)
    panel = [
        {"text": c.source, "id": "A"},
        {"text": "学堂甲。", "id": "B"},
        {"text": "学校甲。", "id": "C"},
        {"text": "学堂甲。", "id": "D"},
        {"text": "学校乙。", "id": "E"},
    ]
    rivals = visible_rivals(c, panel)
    assert rivals == visible_rivals(c, panel[::-1])
    assert rivals[1] == ("学校甲。", "学校乙。")
    with pytest.raises(ValueError):
        visible_rivals(c, panel[:2])
    with pytest.raises(ValueError):
        score_pair(c, c.source, 0, competitors=((c.source, SCHOOL), rivals[1]))
    # A rival with the same sentence does not count as target evidence.
    rivals = ((PRICE + NOTE + "其他报道。", SCHOOL),) * 2
    r = score_pair(c, SCHOOL, 10, competitors=rivals)
    assert r["questions"][0]["after"]["visible"] == 0


def test_linked_candidate_and_query_scope():
    c = fixture(0)
    row = compile_candidate(c, "ORIGINAL", c.source)
    assert score(c, row)["score"] == 0
    with pytest.raises(ValueError):
        score(replace(c, source=c.source + "!"), row)
    with pytest.raises(ValueError):
        score(replace(c, questions=c.questions[::-1]), row)
