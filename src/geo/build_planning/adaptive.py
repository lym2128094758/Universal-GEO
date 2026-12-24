"""Transparent pre-search rule. No scores, outcomes or unobserved failures as input."""

from math import isfinite
from time import perf_counter_ns

from .search import plan
from .state import Problem, World

POLICY = "budget-aware-v1"


def _valid_number(value, upper):
    return type(value) in (float, int) and isfinite(value) and 0 <= value <= upper


def recommend(
    payload, *, transition_ms=0.1, uncertainty=0.0, node_limit=1000, time_ms=250
):
    """Use only facts available before dispatch, including the caller's timing estimate."""
    if (
        not _valid_number(transition_ms, 1e6)
        or not _valid_number(uncertainty, 1.0)
        or any(type(n) is not int or n <= 0 for n in (node_limit, time_ms))
    ):
        raise ValueError("invalid resource or uncertainty estimates")
    p = Problem.model_validate(payload)
    w = World(p)
    state = w.root.state
    n = len(p.actions)
    available = sum(w.reject(state, a) is None for a in p.actions)
    edges = set()
    for action in p.actions:
        features = action.requires.union(*action.any_of)
        for candidate in p.actions:
            if candidate.id != action.id and (
                candidate.id in action.after
                or candidate.provides & features
                or candidate.adds & action.blocks
            ):
                edges.add((candidate.id, action.id))
    density = len(edges) / max(1, n * (n - 1))
    # More queries / blocks leave less time for expansion and downstream re-analysis.
    capacity = max(
        1,
        min(
            node_limit,
            int(
                time_ms
                / max(transition_ms, 0.001)
                / (1 + len(state.blocks) / 100 + len(p.queries) / 10)
            ),
        ),
    )
    min_cost = min((a.cost for a in p.actions), default=0)
    horizon = min(state.steps, state.left // min_cost) if min_cost else state.steps
    static = not p.revocations and not any(
        a.limit > 1
        or a.provides
        or a.invalidates
        or a.adds
        or a.removes
        or a.after
        or a.version
        for a in p.actions
    )
    if not available:
        algorithm, why = "NO_OP", "起点没有合法动作，保留原文"
    elif horizon <= 1:
        algorithm, why = "ROLLING_H1", "预算或步数只支持一步，按绝对增益选择"
    elif static and n >= 12 and time_ms >= 60 and uncertainty < 0.4:
        algorithm, why = "STATIC_CP_SAT", "单次动作且无顺序效应，以静态组合求解"
    elif uncertainty >= 0.65:
        algorithm, why = (
            "ROLLING_H2" if available * (n + 1) < capacity else "BEAM_SEARCH",
            "预测不确定性高，限制前瞻并在执行后重新诊断",
        )
    elif n <= 8 and capacity >= 128:
        algorithm, why = "MEMOIZED_DP", "小规模状态去重，保留精确求解可能"
    elif n <= 16 and density >= 0.12 and capacity >= 300:
        algorithm, why = (
            "BRANCH_AND_BOUND",
            "前置依赖密集，优先展开高分可行前缀并用乐观界剪枝",
        )
    elif not edges and not p.synergy and capacity < 2 * available:
        algorithm, why = "GREEDY", "低预算且无显式依赖协同，优先单位成本增益"
    else:
        algorithm, why = "BEAM_SEARCH", "限制每层宽度并保留多条候选路径"
    return {
        "policy": POLICY,
        "algorithm": algorithm,
        "reasons": [why],
        "features": {
            "actions": n,
            "available": available,
            "dependency_edges": len(edges),
            "density": round(density, 6),
            "budget": state.left,
            "horizon": horizon,
            "transition_ms": transition_ms,
            "uncertainty": uncertainty,
            "blocks": len(state.blocks),
            "queries": len(p.queries),
            "node_limit": node_limit,
            "time_ms": time_ms,
            "estimated_capacity": capacity,
        },
    }


def adaptive_plan(
    payload,
    *,
    transition_ms=0.1,
    uncertainty=0.0,
    node_limit=1000,
    time_ms=250,
    seed=1,
    width=4,
):
    start = perf_counter_ns()
    decision = recommend(
        payload,
        transition_ms=transition_ms,
        uncertainty=uncertainty,
        node_limit=node_limit,
        time_ms=time_ms,
    )
    decision["selection_ms"] = (perf_counter_ns() - start) / 1_000_000
    return plan(
        payload,
        decision["algorithm"],
        node_limit=node_limit,
        time_ms=time_ms,
        seed=seed,
        width=width,
    ) | {"recommendation": decision}
