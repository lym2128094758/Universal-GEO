"""Independent, finite truth checks and failure cases for budget comparisons."""

from copy import deepcopy

import pytest

from geo.build_planning.benchmark import scenario
from geo.build_planning.fair6 import (
    POLICIES,
    independent_replay,
    independent_truth,
    solve,
)
from geo.build_planning.search import EXACT


def snapshot(actions, **changes):
    p = {"source": "SYNTHETIC", "steps": 3, "budget": 4, "actions": actions, **changes}
    return {
        "problem": p,
        "as_of": 9,
        "estimated_at": {a["id"]: 8 for a in actions},
        "interaction_estimated_at": 9,
    }


def test_delayed_negative_prefix_and_positive_interaction_repaid_only_once():
    f = snapshot(
        [
            {"id": "prepare", "gain": -2, "provides": ["ready"]},
            {"id": "finish", "gain": 5, "requires": ["ready"], "limit": 2},
            {"id": "distract", "gain": 4, "excludes": ["finish"]},
        ],
        synergy=[{"members": ["prepare", "finish"], "gain": 8}],
    )
    truth = independent_truth(f)
    assert truth["gain"] == 16 and truth["operations"] == [
        "prepare",
        "finish",
        "finish",
    ]
    assert solve(f, "GREEDY")["gain"] == 4
    assert solve(f, "STATIC_CP_SAT", mode="wall_ms", limit=100)["gain"] <= 4
    result = solve(f, "MEMOIZED_DP")
    assert result["gain"] == 16 and result["strategy_credit"] == {
        "prepare": 2,
        "finish": 14,
    }
    assert result["interaction"] == 8 and result["proven"]


@pytest.mark.parametrize("seed", range(180, 188))
def test_every_exact_policy_matches_second_implementation(seed):
    p = scenario(6, seed % 4, "short", False, seed)
    f = snapshot(**p)
    truth = independent_truth(f)
    for name in EXACT:
        result = solve(f, name, limit=50_000)
        assert result["proven"] and result["upper"] == truth["gain"] == result["gain"]
    for name in ("GREEDY", "BEAM_SEARCH", "ROLLING_H3", "MCTS", "ADAPTIVE"):
        result = solve(f, name, limit=22)
        assert result["attempts"] <= 22 and result["visits"] <= 22
        assert result["gain"] <= truth["gain"] <= result["upper"]


def test_dangling_reference_never_valid_even_at_an_intermediate_step():
    f = snapshot(
        [
            {"id": "remove", "gain": 8, "removes": ["b/doc"]},
            {"id": "unlink", "gain": -1, "removes": ["a/ref"]},
            {"id": "restore", "gain": 9, "adds": ["b/doc"]},
        ],
        blocks=["a/ref", "b/doc"],
    )
    f["references"] = {"a/ref": ["b/doc"]}
    assert independent_replay(f, ["remove", "restore"]) is None
    assert independent_truth(f)["gain"] == 16
    for name in POLICIES:
        if name in ("PARETO", "RISK_SENSITIVE"):
            continue
        r = solve(
            f,
            name,
            mode="wall_ms" if name == "STATIC_CP_SAT" else "attempts",
            limit=120,
        )
        assert independent_replay(f, r["operations"]) is not None
        assert r["operations"][:1] != ["remove"]


def test_checkpoint_budget_and_fact_permissions_are_enforced_independently():
    f = snapshot(
        [
            {"id": "pay", "gain": 20, "cost": 4},
            {"id": "unsafe", "gain": 80, "facts": ["x"]},
            {"id": "safe", "gain": 2, "evidence": ["ok"], "version": "fresh"},
        ],
        spent=1,
        authorized=["expired", "ok"],
        used_evidence=["expired"],
        revocations={0: ["expired"]},
        facts={"x": "expired"},
        checkpoints=[{"article": "old", "used_evidence": ["ok"]}],
    )
    assert independent_replay(f, ["pay"]) is None
    assert independent_replay(f, ["unsafe"]) is None
    assert independent_truth(f)["checkpoint"] == "old"
    assert solve(f, "A_STAR")["operations"] == ["safe"]


def test_future_interventions_outcomes_and_stale_forecast_provenance_are_blocked():
    f = snapshot([{"id": "demo", "gain": 1}])
    for changes in (
        {"estimated_at": {"demo": 10}},
        {"estimated_at": {}},
        {"observed_gain": 99},
        {"problem": {**f["problem"], "revocations": {1: ["secret"]}}},
    ):
        with pytest.raises(ValueError):
            solve({**f, **changes}, "GREEDY")
    with pytest.raises(ValueError):
        solve(f, "STATIC_CP_SAT")
    with pytest.raises(ValueError):
        independent_truth(f, max_prefixes=1)
    with pytest.raises(ValueError):
        solve(f, "RISK_SENSITIVE")


def test_pareto_tradeoffs_and_risk_penalty_are_explicit():
    f = snapshot(
        [{"id": "a", "gain": 6}, {"id": "b", "gain": 7}],
        queries=["first", "second"],
        steps=1,
    )
    f["query_deltas"] = {
        "a": {"first": 8, "second": -2},
        "b": {"first": -1, "second": 8},
    }
    f["uncertainty"] = {"a": 1, "b": 6}
    saved = deepcopy(f)
    r = solve(f, "PARETO")
    assert {tuple(n["operations"]) for n in r["alternatives"]} == {(), ("a",), ("b",)}
    assert solve(f, "RISK_SENSITIVE")["operations"] == ["a"]
    assert r["gain"] == 7 and f == saved
    f["query_deltas"]["b"]["first"] = 1
    with pytest.raises(ValueError):
        solve(f, "PARETO")


def test_mcts_terminal_revisits_cannot_spin_forever_on_a_zero_cost_leaf():
    f = snapshot([{"id": "single", "cost": 0, "gain": 1}], steps=1)
    r = solve(f, "MCTS", limit=19)
    assert r["visits"] == 19 and r["attempts"] == 1 and r["gain"] == 1


def test_prerequisites_cycle_and_negative_synergy_do_not_raise_upper_bound_errors():
    f = snapshot(
        [
            {
                "id": "a",
                "gain": 3,
                "any_of": [["unavailable", "open"]],
                "version": "new",
            },
            {"id": "b", "gain": 4, "after": ["a"], "requires": ["open"]},
            {"id": "c", "gain": 10, "version": "origin"},
        ],
        features=["open"],
        synergy=[{"members": ["a", "b"], "gain": -9}],
    )
    assert independent_replay(f, ["c"]) is None
    assert independent_replay(f, ["b"]) is None
    assert independent_replay(f, ["a", "b"])["gain"] == -2
    assert solve(f, "BRANCH_AND_BOUND")["gain"] == independent_truth(f)["gain"] == 3
