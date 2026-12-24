import pytest

from geo.build_planning import ALGORITHMS, plan
from geo.build_planning.benchmark import scenario, valid
from geo.build_planning.recovery import resume
from geo.build_planning.state import Problem, World


def problem(*actions, **kwargs):
    return {"budget": 5, "steps": 4, "actions": list(actions), **kwargs}


def op(key, gain, **kwargs):
    return {"id": key, "gain": gain, **kwargs}


def test_multiblock_joint_negative_prerequisite():
    data = problem(
        op(
            "split",
            -1,
            blocks=["a", "b"],
            removes=["b"],
            adds=["x", "y"],
            provides=["S"],
        ),
        op("tag", 0, provides=["T"]),
        op("answer", 10, blocks=["x", "y"], requires=["T"], any_of=[["S", "S2"]]),
        op("decoy", 3, excludes=["answer"]),
        blocks=["a", "b"],
        steps=3,
    )
    for name in (
        "EXHAUSTIVE_SEARCH",
        "A_STAR",
        "MEMOIZED_DP",
        "BRANCH_AND_BOUND",
        "ROLLING_H3",
    ):
        r = plan(data, name)
        assert r["gain"] == 9 and r["trace"][-1]["blocks"] == ["a", "x", "y"]
    assert plan(data, "GREEDY")["gain"] == 3


def test_optimistic_covers_repeats_synergy_and_history():
    data = problem(
        op("X", 3, limit=3),
        op("Y", -2),
        op("Z", 4),
        history=["X"],
        synergy=[
            {"members": ["X", "Y", "Z"], "gain": 8},
            {"members": ["X", "Z"], "gain": 1},
        ],
    )
    w = World(Problem.model_validate(data))
    assert w.optimistic(w.root) == 19
    r = plan(data, "A_STAR")
    assert r["operations"].count("X") == 2 and r["gain"] == 17 and r["optimal"]
    assert plan(data, "A_STAR", node_limit=1)["optimal"] is False


def test_delete_effect_and_symmetric_exclusion():
    p = problem(
        op("a", 4, invalidates=["T"]),
        op("z", 4, requires=["T"]),
        op("b", 5, excludes=["a", "z"]),
        features=["T"],
    )
    assert plan(p, "A_STAR")["operations"] == ["z", "a"]
    with pytest.raises(ValueError, match="PREREQUISITE"):
        World(Problem.model_validate(p)).replay(["a", "z"])


def test_permission_and_revocation_recovery():
    p = problem(
        op("a", 9, facts=["F"], version="v2"),
        op("b", 3),
        op("missing", 10, facts=["M"]),
        facts={"F": "e1"},
        authorized=["e1", "e2"],
        article="v1",
    )
    after = resume(p, "a", accepted=True, charged=2, revoked=["e1"])
    r = plan(after, "A_STAR")
    assert (
        r["operations"] == ["b"]
        and r["spent"] == 3
        and r["fallback"] == ["CHECKPOINT:v1"]
    )
    with pytest.raises(ValueError, match="checkpoint"):
        plan(after | {"checkpoints": []})
    assert set(r["excluded"].values()) == {"UNAUTHORIZED"}
    with pytest.raises(ValueError):
        resume(p, "missing", accepted=True, charged=0)


def test_fault_replanning_retains_paid_attempts():
    p = problem(
        op("first", 8, provides=["s"]),
        op("alternative", 2, provides=["s"]),
        op("next", 10, requires=["s"]),
        revocations={1: ["e1"], 2: ["e2"]},
        authorized=["e1", "e2"],
    )
    p = resume(p, "first", accepted=False, charged=3)
    r = plan(p, "A_STAR")
    assert r["operations"] == ["alternative", "next"] and r["spent"] == 5
    assert (
        r["trace"][0]["authorized"] == [] and r["excluded"]["first"] == "PRIOR_FAILURE"
    )


def test_no_self_support_and_no_version_cycle():
    p = problem(
        op("self", 8, requires=["s"], provides=["s"]),
        op("edit", 2, version="v2", limit=3),
        op("back", 10, version="origin", after=["edit"]),
    )
    assert plan(p, "MEMOIZED_DP")["operations"] == ["edit"]
    assert plan(p, "NO_OP")["gain"] == 0


def test_static_solves_knapsack_without_dynamic_claim():
    p = problem(op("a", 3, cost=1), op("b", 6, cost=2), op("c", 4, cost=1), budget=2)
    r = plan(p, "STATIC_CP_SAT", time_ms=2000)
    assert r["cp_status"] == "OPTIMAL" and r["gain"] == 7 and not r["optimal"]


def test_input_guardrails():
    p = problem(op("k", 1))
    for wrong in (
        {"gold": "forbidden"},
        {"source": "EVALUATION_GOLD"},
        {"actions": [op("x", 0, cost=-1)]},
        {"actions": [op("x", 1), op("x", 2)]},
        {"actions": [op("NO_OP", 1)]},
    ):
        with pytest.raises(ValueError):
            plan(p | wrong)
    with pytest.raises(ValueError):
        plan(p, "unknown")


def test_regression_all_policies_checked_independently():
    for seed in (42001, 42042):
        data = scenario(6, 3, "long", seed % 2, seed)
        reference = plan(data, "EXHAUSTIVE_SEARCH", time_ms=2000, node_limit=4000)
        assert reference["optimal"]
        for name in ALGORITHMS:
            r = plan(data, name, node_limit=256, time_ms=1000)
            assert valid(data, r) and r["nodes"] <= 256
            assert r["gain"] <= reference["gain"] <= r["bound"]
            if r["optimal"]:
                assert r["gain"] == reference["gain"]


def test_queries_managed_strategies_and_risk():
    p = problem(
        op("x", 5, queries=["q2"]),
        op("y", 10, strategy="s2"),
        op("z", 4, risk=3),
        strategies=["x", "z"],
        risk_budget=2,
        queries=["q1"],
    )
    assert plan(p)["excluded"] == {
        "x": "UNRELATED_QUERY",
        "y": "STRATEGY",
        "z": "BUDGET",
    }
