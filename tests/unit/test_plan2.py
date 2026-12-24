import pytest
from plan2_eval import static

from geo.build_planning import plan
from geo.build_planning.adaptive import adaptive_plan, recommend
from geo.build_planning.benchmark import scenario, valid


def test_static_scope_and_budget_aware_dispatch():
    case = scenario(6, 1, "short", False, 42001)
    seq = adaptive_plan(case)
    assert (
        valid(case, seq)
        and seq["optimal"]
        and seq["recommendation"]["algorithm"] == "MEMOIZED_DP"
    )
    assert plan(case, "STATIC_CP_SAT")["gain"] < seq["gain"]
    flat = static(case)
    assert (
        plan(flat, "STATIC_CP_SAT")["gain"] == plan(flat, "EXHAUSTIVE_SEARCH")["gain"]
    )
    assert recommend({**case, "budget": 0})["algorithm"] == "NO_OP"
    assert (
        recommend(static(scenario(18, 1, "short", False, 2)))["algorithm"]
        == "STATIC_CP_SAT"
    )
    with pytest.raises(ValueError):
        recommend(case, uncertainty=float("nan"))
