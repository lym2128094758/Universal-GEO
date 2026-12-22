from dataclasses import asdict
from decimal import ROUND_HALF_UP, Decimal
from itertools import combinations
from random import Random

import pytest

from geo.decision.gating import PRIORITY, finish, preflight
from geo.decision.ranker_port import (
    ColdStartRanker,
    ScoreInputs,
    policy_config,
    severity,
)
from geo.decision.solver_cpsat import Budget, Constraints, Option, optimize
from geo.shared.contracts.enums import ActionType


def exhaustive(options, budget, limits):
    items = {row.strategy_id: row for row in options}
    result = []
    for n in range(len(items) + 1):
        for subset in combinations(items, n):
            picked = set(subset)
            if (
                n > budget.steps
                or not set(limits.required) <= picked
                or any(not items[key].eligible for key in picked)
            ):
                continue
            if any(
                sum(getattr(items[key], metric) for key in picked)
                > getattr(budget, metric)
                for metric in ("edit", "added", "cost")
            ):
                continue
            if any(a in picked and b in picked for a, b in limits.excludes) or any(
                b in picked and a not in picked for a, b in limits.requires
            ):
                continue
            utility = sum(
                int(
                    (Decimal(str(items[key].utility)) * 10000).quantize(
                        Decimal(1), rounding=ROUND_HALF_UP
                    )
                )
                for key in picked
            )
            utility += sum(
                int(
                    (Decimal(str(value)) * 10000).quantize(
                        Decimal(1), rounding=ROUND_HALF_UP
                    )
                )
                for a, b, value in limits.interactions
                if {a, b} <= picked
            )
            result.append((utility, picked))
    return sorted(
        result,
        key=lambda item: (
            -item[0],
            len(item[1]),
            sorted((items[key].rank, key) for key in item[1]),
        ),
    )


def test_phase10_six_candidates_mock_witness():
    # Appendix J/§12.4 demonstration values only, including the positive fixture synergy.
    a, b, c, d, e, f = (f"STR_CORE_{number:04}" for number in (9, 13, 4, 1, 2, 12))
    options = (
        Option(a, 0.16, 10, 500, 80, 100),
        Option(b, 0.21, 18, 1200, 300, 250),
        Option(c, 0.24, 30, 1000, 260, 250),
        Option(d, 0.19, 50, 800, 120, 150),
        Option(e, 0.15, 55, 900, 220, 200),
        Option(f, 0.22, 40, 1500, 380, 300),
    )
    budget = Budget(3, 2500, 700, 1000)
    limits = Constraints(
        requires=((b, c), (b, f)), excludes=((d, e),), interactions=((b, c, 0.04),)
    )
    ranked = exhaustive(options, budget, limits)
    assert 2 ** len(options) == 64
    assert len(ranked) == 12
    assert [r[0] for r in ranked[:3]] == [5600, 4900, 4000]
    actual = optimize(options, budget, limits)
    assert actual["status"] == "OPTIMAL"
    assert actual["objective"] == actual["best_bound"] == 5600
    assert actual["selected"] == [a, b, d]
    assert set(actual["selected"]) == ranked[0][1]


@pytest.mark.parametrize("seed", range(12))
def test_random_small_solve_matches_independent_oracle(seed):
    rng = Random(seed)
    n = 7
    rows = tuple(
        Option(
            str(i),
            rng.randint(-50, 100) / 100,
            i,
            rng.randrange(4),
            rng.randrange(7),
            rng.randrange(4),
            rng.randrange(4) != 0,
        )
        for i in range(n)
    )
    budget = Budget(3, 6, 12, 5)
    pairs = list(combinations([r.strategy_id for r in rows], 2))
    limits = Constraints(
        requires=tuple(rng.sample(pairs, 3)),
        excludes=tuple(rng.sample(pairs, 4)),
        interactions=tuple((a, b, 0.01) for a, b in rng.sample(pairs, 2)),
    )
    oracle = exhaustive(rows, budget, limits)[0]
    solved = optimize(rows, budget, limits)
    assert solved["status"] == "OPTIMAL" and solved["objective"] == oracle[0]
    assert set(solved["selected"]) == oracle[1]
    again = optimize(tuple(reversed(rows)), budget, limits)
    assert (
        again["selected"] == solved["selected"]
        and again["best_bound"] == solved["best_bound"]
    )


def test_frozen_industry_and_education_mock_cases():
    def sid(num):
        return f"STR_CORE_{num:04}"

    education = (
        Option(sid(7), 0.068, 28, 800, 100, 100),
        Option(sid(1), 0.060, 50, 1000, 100, 100),
    )
    assert optimize(education, Budget(3, 2000, 700, 1000), Constraints())[
        "selected"
    ] == [sid(7), sid(1)]
    industrial = (
        Option(sid(13), 0.072, 18, 1500, 150, 100),
        Option(sid(4), 0.078, 30, 1500, 150, 100),
        Option(sid(14), 0.075, 45, 1200, 150, 100),
    )
    rules = Constraints(requires=((sid(13), sid(4)), (sid(4), sid(14))))
    assert optimize(industrial, Budget(3, 4500, 700, 1000), rules)["selected"] == [
        sid(13),
        sid(4),
        sid(14),
    ]
    assert optimize(industrial, Budget(3, 2000, 700, 1000), rules)["selected"] == [
        sid(13)
    ]


def test_conditional_0004_0014_in_real_solver():
    from geo.decision.scheme_zero import _relations
    from geo.strategies.loader import load_seed
    from geo.strategies.predicates import Signal

    graph = load_seed().graph
    options = tuple(
        Option(f"STR_CORE_{i:04}", 0.2, i, 0, 0, 0, i != 13) for i in (4, 13, 14)
    )
    args = Budget(3, 1000, 700, 1000)
    for intent, wanted in (("comparison", []), ("definition", ["STR_CORE_0014"])):
        constraints, unknown = _relations(
            graph, {"query.intent_type": Signal(intent)}, options
        )
        assert not unknown
        assert optimize(options, args, constraints)["selected"] == wanted


def test_solver_status_and_tie_breaks():
    a = Option("a", 0.5, 1, 100, 200, 300)
    b = Option("b", 0.5, 2, 100, 200, 300)
    budget = Budget(1, 100, 200, 300)
    assert optimize((b, a), budget, Constraints())["selected"] == ["a"]
    assert optimize((b, a), Budget(1, 100, 199, 300), Constraints())["objective"] == 0
    assert optimize((b, a), Budget(1, 100, 200, 299), Constraints())["selected"] == []
    invalid = optimize((a, b), budget, Constraints(precedes=(("a", "b"), ("b", "a"))))
    assert invalid["status"] == "MODEL_INVALID"
    unsat = optimize((a, b), budget, Constraints(required=("a", "b")))
    assert unsat["status"] == "INFEASIBLE"
    for status in ("UNKNOWN", "INFEASIBLE", "MODEL_INVALID"):
        assert finish([], {"status": status}, {}).action == ActionType.HOLD_PUBLISH
    assert (
        finish([], {"status": "FEASIBLE", "objective": 0}, {}).reason
        == "SOLVER_NON_POSITIVITY_UNPROVEN"
    )
    assert optimize((a, b), budget, Constraints(precedes=(("a", "b"),)))[
        "selected"
    ] == ["a"]
    assert optimize((a, b), budget, Constraints(requires=(("b", "a"),)))[
        "selected"
    ] == ["b"]


def test_formula_keeps_nulls_and_declared_priors():
    cfg = policy_config()
    assert not cfg["production_weights_approved"] and cfg["interaction_weight"] == 0
    ranker = ColdStartRanker(cfg)
    missing = ranker.score(ScoreInputs(None, True, 0.02, 0.1, 0, False))
    assert missing["raw_rank_score"] is None
    assert missing["historical_observations"]["historical_failure"] is None
    assert missing["applied"]["failure_rate"] == 0.25
    assert missing["calibrated_uplift"] is None
    known = ranker.score(
        ScoreInputs(0.8, True, 0.02, 0.1, 0.5, False, historical_failure=0.0)
    )
    assert known["raw_rank_score"] == pytest.approx(sum(known["terms"].values()))
    assert known["historical_observations"]["historical_failure"] == 0
    assert severity(0.2, 0.6, 0, higher_is_healthier=True) == pytest.approx(2 / 3)
    assert severity(0.9, 0.6, 1, higher_is_healthier=False) == pytest.approx(0.75)


def test_all_frozen_actions_and_guard_priority():
    assert len(PRIORITY) == 13 and set(PRIORITY) == set(ActionType)
    base = {
        "corrupt": False,
        "disputed": False,
        "all_facts_expired": False,
        "ax": None,
        "freeze_ratio": 0.0,
        "facts_missing": False,
        "profile": {},
    }
    routes = (
        ({"disputed": True, "ax": 0}, ActionType.HOLD_PUBLISH),
        ({"freeze_ratio": 0.95}, ActionType.REJECT_UNRECOVERABLE),
        ({"ax": 0}, ActionType.AX_FIX_ONLY),
        ({"facts_missing": True}, ActionType.REQUEST_MISSING_FACTS),
        (
            {"profile": {"high_traffic": True, "stable_citations": True}},
            ActionType.NO_OP,
        ),
        ({"profile": {"topic_mismatch": True}}, ActionType.RETARGET_TOPIC),
        ({"profile": {"multiple_intents": True}}, ActionType.SPLIT_ARTICLES),
        ({"profile": {"format_mismatch": True}}, ActionType.CHANGE_FORMAT),
    )
    for change, expected in routes:
        assert preflight(**(base | change)).action == expected
    assert preflight(**base) is None
    success = {"status": "OPTIMAL", "objective": 12}
    for picks, profile, expected in (
        (
            ["STR_CORE_0009"],
            {"validated_zero_traffic": True, "restructure_needed": True},
            ActionType.FULL_RESTRUCTURE,
        ),
        (["STR_CORE_0013"], {}, ActionType.INJECT_FACTS),
        (["STR_CORE_0002"], {}, ActionType.ADJUST_ORG),
        (["STR_CORE_0009"], {}, ActionType.MICRO_EDIT),
        (["STR_CORE_0009"], {"merge_validated": True}, ActionType.MERGE_AND_DERIVE),
    ):
        assert finish(picks, success, profile).action == expected
    assert asdict(Budget(3, 2000, 700, 1000))["steps"] == 3
