"""Separate synthetic planning comparisons. Real article cases are never counted here."""

import argparse
import json
import random
import tracemalloc
from dataclasses import replace
from itertools import permutations
from pathlib import Path
from time import perf_counter

from study_geo_plan001 import OBJECTIVE, SCENARIOS, scenario

from geo.decision.plan002_search import explore, receding_choice
from geo.decision.shadow_models import Action, Edit, Kind, Verification
from geo.decision.shadow_planner import Limits, Method, parse_state, run, transition

SOURCE = "# 合成算法夹具\n\n前置条件和成本仅用于搜索实验。"
DEPTH = 3
LIMIT = 300


def scaled(size, seed):
    root, base = scenario("original_sufficient", SOURCE)
    rng = random.Random(seed)
    values = [rng.randint(-3, 8) for _ in range(size)]
    prerequisites = [
        () if i < 3 or rng.random() < 0.6 else (str(rng.randrange(i)),)
        for i in range(size)
    ]
    root = root.model_copy(
        update={
            "assessment": root.assessment.model_copy(
                update={"proxy": (("answer_support", 0.0),)}
            )
        }
    )

    def offers(state, _):
        done = set(state.applied)
        return [
            Action(
                id=str(i),
                strategy="synthetic",
                strategy_version="1",
                operation="OP_02B",
                kind=Kind.SIMULATED,
                purpose="bounded constraint fixture",
                expected_digest=state.content_digest,
                prior_gain=float(value),
                requires_actions=prerequisites[i],
                edits=(
                    Edit(
                        at=len(state.content.encode()),
                        before="",
                        after=f"\n\n节点{i:02d}",
                    ),
                ),
            )
            for i, value in enumerate(values)
            if str(i) not in done
        ]

    def analyze(_state, ir):
        chosen = [
            int(x.normalized_text.removeprefix("节点"))
            for x in ir.blocks
            if x.normalized_text.startswith("节点")
            and x.normalized_text.removeprefix("节点").isdigit()
        ]
        return root.assessment.model_copy(
            update={
                "proxy": (("answer_support", float(sum(values[i] for i in chosen))),)
            }
        )

    return (
        root,
        replace(
            base,
            offers=offers,
            analyze=analyze,
            verify=lambda *_: Verification(status="PASS", mode="SIMULATED"),
        ),
        {
            "values": values,
            "requires": prerequisites,
            "seed": seed,
        },
    )


def metrics(root, ports, method):
    limits = Limits(depth=DEPTH, width=4, evaluations=LIMIT)

    def score(state):
        return OBJECTIVE.score(root, state)

    if method in set(Method):
        result = run(
            root, ports, OBJECTIVE, Method(method), limits=limits, simulate=True
        )
        return (
            result.research_reward,
            result.action_path,
            result.stop,
            result.attempts,
            None,
        )
    if method.startswith("ROLL_"):
        state, traces, expanded = root, [], 0
        remaining = LIMIT
        for _ in range(DEPTH):
            action, search = receding_choice(
                state,
                ports,
                score,
                horizon=int(method[-1]),
                evaluations=remaining,
                simulate=True,
            )
            traces.extend(search.attempts)
            expanded += search.expanded
            remaining -= len(search.attempts)
            if action is None or remaining < 1:
                break
            child, trace = transition(state, action, ports, simulate=True)
            traces.append(trace)
            remaining -= 1
            if child is None:
                break
            state = child
            if remaining < 1:
                break
        return score(state), state.applied, "HEURISTIC", traces, expanded
    result = explore(root, ports, score, limits=limits, beam=False, simulate=True)
    return (
        score(result.best),
        result.best.applied,
        "HEURISTIC",
        result.attempts,
        result.expanded,
    )


def permutation_oracle(name, root, ports):
    """Independent small-instance order enumeration using the same safety port."""
    keys = [rule.id for rule in SCENARIOS[name]]
    best = 0.0
    for n in range(1, DEPTH + 1):
        for order in permutations(keys, n):
            state = root
            for key in order:
                action = next(
                    (
                        a
                        for a in ports.offers(state, parse_state(state, state.content))
                        if a.id == key
                    ),
                    None,
                )
                if action is None:
                    break
                child, _ = transition(state, action, ports, simulate=True)
                if child is None:
                    break
                state = child
            else:
                best = max(best, OBJECTIVE.score(root, state))
    return best


def run_study():
    cases = [(name, *scenario(name, SOURCE), None) for name in SCENARIOS]
    for size in (6, 9, 12, 20, 40, 80):
        for seed in (42, 57):
            cases.append((f"random-{size}-{seed}", *scaled(size, seed)))
    for name, root, ports, config in cases:
        oracle = permutation_oracle(name, root, ports) if config is None else None
        for method in (*Method, "ROLL_2", "ROLL_3", "BEST_FIRST"):
            start = perf_counter()
            tracemalloc.start()
            try:
                gain, actions, stop, trace, expanded = metrics(root, ports, method)
                _, peak = tracemalloc.get_traced_memory()
            finally:
                tracemalloc.stop()
            yield {
                "case": name,
                "method": method,
                "config": config,
                "depth": DEPTH,
                "attempt_budget": LIMIT,
                "gain": gain,
                "actions": actions,
                "stop": stop,
                "oracle_known_transition_upper_comparison": oracle,
                "oracle_gap": oracle - gain if oracle is not None else None,
                "expanded": expanded,
                "wall_s": perf_counter() - start,
                "python_peak_bytes": peak,
                "accepted_transitions": sum(
                    item.status == "ACCEPTED" for item in trace
                ),
                "trace": [item.model_dump(mode="json") for item in trace],
            }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    with args.output.open("w", encoding="utf8") as stream:
        for row in run_study():
            stream.write(json.dumps(row, ensure_ascii=False) + "\n")


if __name__ == "__main__":
    main()
