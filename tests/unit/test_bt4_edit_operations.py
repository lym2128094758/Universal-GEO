from copy import deepcopy

import pytest

from geo.studio.bt4_edits import generate
from geo.studio.bt4_plan import plan
from geo.studio.bt4_proof import MODES, verify_edit
from geo.studio.bt4_semantics import analyze
from geo.studio.core002_patch import replay

TEXT = "背景介绍。甲馆位于长沙。乙馆位于上海。丙馆位于南京。"
QS = ["甲馆位于哪里？", "乙馆位于哪里？", "丙馆位于哪里？"]
EXAMPLES = [
    (
        "move",
        "春季记录由档案室保管。秋季记录由档案室保管。",
        [],
        "秋季记录由档案室保管。\n\n春季",
    ),
    ("extract", TEXT, QS, "甲馆位于长沙。乙馆位于上海。\n\n背景介绍。"),
    ("compress", "甲馆位于长沙。甲馆提供展览。", [], "甲馆位于长沙，提供展览。"),
    ("direct_answer", TEXT, QS, "问：甲馆位于哪里？\n答：甲馆位于长沙。"),
    ("qa_block", TEXT, QS, "乙馆位于上海。\n\n问：丙馆位于哪里？"),
    (
        "condition_bind",
        "前言。甲套餐月费为100元。甲套餐仅限学生。结尾。",
        [],
        "前言。甲套餐月费为100元，仅限学生。结尾。",
    ),
    (
        "entity_disambiguate",
        "星河图书馆，简称星图。星图提供借阅服务。",
        [],
        "星河图书馆提供借阅服务。",
    ),
    (
        "self_contained",
        "星河图书馆位于长沙。\n\n该馆提供借阅服务。",
        [],
        "\n\n星河图书馆提供借阅服务。",
    ),
    (
        "exception_scope",
        "前言。甲套餐提供送餐服务。甲套餐不适用于周末。结尾。",
        [],
        "前言。甲套餐提供送餐服务，但不适用于周末。结尾。",
    ),
    (
        "table",
        "甲机型在标准工况下功率为5千瓦。甲机型在节能工况下功率为3千瓦。",
        [],
        "|甲机型|节能工况下|功率|3|千瓦|",
    ),
    (
        "list",
        "办事流程：先登记；再审核；最后取件。",
        [],
        "1. 登记。\n2. 审核。\n3. 取件。",
    ),
    (
        "source_bind",
        "甲馆位于长沙（来源：《甲馆年报》）。",
        [],
        "据《甲馆年报》，甲馆位于长沙。",
    ),
]


@pytest.mark.parametrize("mode,s,qs,expected", EXAMPLES)
def test_reconstruction_and_unrelated_edit(mode, s, qs, expected):
    assert set(MODES) == {x[0] for x in EXAMPLES}
    r = next(
        r for r in generate(s, qs) if r["mechanism"] == mode and expected in r["text"]
    )
    assert r["proof"]["operation_proved"] and r["restored"]
    assert replay(s, r["proof"]["journal"]) == r["text"]
    assert replay(r["text"], r["proof"]["journal"], undo=True) == s
    if mode not in {"move", "direct_answer"}:
        assert not r["eligible"]
    kwargs = {
        "spans": r["spans"],
        "mode": mode,
        "questions": r["questions"],
        "evidence": r["evidence"],
    }
    assert verify_edit(s, r["text"] + "价格不变。", **kwargs)["state"] == "HARD_BLOCK"
    wrong = deepcopy(r["evidence"])
    wrong[0]["source_hash"] = "0" * 64
    assert (
        verify_edit(s, r["text"], **(kwargs | {"evidence": wrong}))["state"]
        == "HARD_BLOCK"
    )


@pytest.mark.parametrize("strategy", ["greedy", "beam", "rolling", "exact"])
def test_reparsed_checkpoints_and_budget(strategy):
    observed = []

    def parser(t, q):
        observed.append(t)
        return analyze(t, q)

    result = plan(TEXT, QS, parser, budget=2, rounds=5, strategy=strategy)
    assert result["round_count"] == 2 and result["remaining_budget"] == 0
    s = TEXT
    for st in result["rounds"]:
        assert st["source"] == s and st["text"] != s and st["text"] in observed
        assert st["original_gate"][::2] == ["PASS", "PASS"]
        assert st["semantic_checkpoint"]["questions"][0]["status"] == "FULLY_SUPPORTED"
        assert st["diff"] and not st["authorized_for_save"]
        s = st["text"]
    assert s == result["final"] and len(set(observed)) >= 3


def test_exact_tree_limits_and_no_old_version():
    r = plan(TEXT, QS, strategy="exact", beam_width=1)
    assert r["exact_complete"] and r["explored_states"] == 15
    assert r["round_count"] == 3
    cut = plan(TEXT, QS, strategy="exact", exact_limit=1)
    assert (
        not cut["exact_complete"] and cut["truncated"] and cut["explored_states"] == 1
    )
    stale = analyze(TEXT, QS)
    assert not plan(TEXT, QS, lambda t, q: stale)["changed"]
    assert not plan(TEXT, QS, frozen=[(1, 2)])["changed"]


def test_revoke_after_first_selection():
    def parser(t, q):
        return analyze(t, q, frozen=[] if t == TEXT else ["revoked"])

    assert not plan(TEXT, QS, parser)["changed"]


def test_false_evidence_and_ambiguous_pronouns():
    for s in ["甲馆与乙馆位于长沙。该馆提供借阅。", "甲馆位于乙馆附近。该馆提供借阅。"]:
        assert "self_contained" not in {r["mechanism"] for r in generate(s)}
    s = "甲套餐月费为100元。甲套餐仅限学生。"
    q = ["甲套餐月费是多少？"]
    assert not any(r["eligible"] for r in generate(s, q)[1:])
    assert not any(
        r["eligible"]
        for r in generate(
            "甲馆位于长沙。乙馆位于北京。", ["甲馆位于哪里，乙馆位于哪里？"]
        )[1:]
    )


def test_planner_rejects_whitespace_revisit(monkeypatch):
    from geo.studio import bt4_plan

    def loop(s, *args, **kwargs):
        return [
            {"id": "NO_OP"},
            {
                "id": "repeat",
                "mechanism": "move",
                "eligible": True,
                "restored": True,
                "state": "AUTO_PASS",
                "text": s + "\n",
            },
        ]

    monkeypatch.setattr(bt4_plan, "generate", loop)
    r = plan(TEXT, QS)
    assert not r["changed"] and r["blocked"] == {"CYCLE": 1}
