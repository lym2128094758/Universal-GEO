"""Compare bounded search policies over real, independently verified text checkpoints."""

import argparse
import json
import tracemalloc
from collections import Counter
from dataclasses import dataclass
from itertools import product
from pathlib import Path
from time import perf_counter

from ortools.sat.python import cp_model

from geo.application.hybrid_retrieval import tokenize
from geo.build_strategy import fingerprint
from geo.build_verify import verify
from geo.experiments.local_pilot_retrieval import rank
from scripts.evaluate_real119 import (
    competitors,
    evidence_coverage,
    indexed_passages,
    shown,
)
from scripts.run_pipeline099 import write

POLICIES = (
    "NO_OP",
    "SINGLE",
    "GREEDY",
    "STATIC_CP_SAT",
    "ROLLING_H2",
    "BEAM",
    "BOUNDED_BRANCH",
    "EXACT_SMALL",
)
EDIT_LIMITS = (1, 2, 3)
NODE_LIMIT = 12
SECONDS = 0.8
PROXY_BUDGET = 256


@dataclass(frozen=True, slots=True)
class State:
    actions: tuple
    body: str
    score: int
    visible: tuple


def observe(body, query, competition):
    documents = indexed_passages(body, competition)
    rankings = rank(query, documents, None)["bm25"]
    visible, _ = shown(documents, [row["key"] for row in rankings[:5]], PROXY_BUDGET)
    target_visible = set()
    for key, text in visible:
        if key.startswith("T/"):
            target_visible.update(tokenize(text))
    return len(set(tokenize(query)) & target_visible), tuple(visible)


def state_key(state):
    return (state.score, -len(state.actions), tuple(-i for i in state.actions))


class Evaluation:
    def __init__(self, case, competition, steps):
        self.case = case
        self.competition = competition
        self.steps = steps
        self.choices = tuple(sorted(x["boundary"] for x in case["options"]))
        self.deadline = perf_counter() + SECONDS
        root = case["source"]
        score, visible = observe(root, case["query"], competition)
        self.root = State((), root, score, visible)
        self.states = {(): self.root}
        self.events = []
        self.attempted = 0
        self.stopped = None

    def children(self, state):
        for position in self.choices:
            if position not in state.actions and len(state.actions) < self.steps:
                child = self.transition(state, position)
                if child is not None:
                    yield child

    def transition(self, state, position):
        path = tuple(sorted((*state.actions, position)))
        if path in self.states:
            return self.states[path]
        if self.attempted >= NODE_LIMIT or perf_counter() >= self.deadline:
            self.stopped = "BUDGET"
            return None
        self.attempted += 1
        source = self.case["source"]
        patches = [{"start": p, "end": p, "before": "", "after": "\n\n"} for p in path]
        parts = []
        cursor = 0
        for offset in path:
            if source[offset - 1] not in "。！？":
                raise ValueError("out-of-scope sentence boundary")
            parts.extend((source[cursor:offset], "\n\n"))
            cursor = offset
        parts.append(source[cursor:])
        candidate = "".join(parts)
        verdict = verify(
            source,
            candidate,
            source_sha256=self.case["source_sha256"],
            patches=patches,
            queries=[self.case["query"]],
        )["status"]
        new = None
        if verdict == "PASS" and perf_counter() <= self.deadline:
            score, packed = observe(candidate, self.case["query"], self.competition)
            if perf_counter() <= self.deadline:
                new = State(path, candidate, score, packed)
        if perf_counter() > self.deadline:
            self.stopped = "BUDGET"
        self.events.append(
            {
                "from": list(state.actions),
                "boundary": position,
                "to": list(path),
                "candidate_sha256": fingerprint(candidate),
                "verdict": verdict,
                "proxy_before": state.score,
                "proxy_after": new.score if new else None,
            }
        )
        self.states[path] = new
        return new


def static(bench):
    roots = list(bench.children(bench.root))
    if not roots or bench.stopped:
        return
    problem = cp_model.CpModel()
    chosen = [problem.new_bool_var(f"boundary_{i}") for i in range(len(roots))]
    problem.add(sum(chosen) <= bench.steps)
    problem.maximize(
        sum(
            z * ((r.score - bench.root.score) * 10 - 1)
            for z, r in zip(chosen, roots, strict=True)
        )
    )
    engine = cp_model.CpSolver()
    engine.parameters.max_time_in_seconds = max(0.001, bench.deadline - perf_counter())
    engine.parameters.num_search_workers = 1
    if engine.solve(problem) not in (cp_model.OPTIMAL, cp_model.FEASIBLE):
        bench.stopped = "CP_NOT_SOLVED"
        return
    state = bench.root
    for node, pick in zip(roots, chosen, strict=True):
        if engine.value(pick):
            state = bench.transition(state, node.actions[0])
            if state is None:
                break
            yield state


def explore(bench, policy):
    if policy == "NO_OP":
        return
    if policy == "STATIC_CP_SAT":
        yield from static(bench)
        return
    if policy in {"SINGLE", "GREEDY", "ROLLING_H2"}:
        state = bench.root
        for _ in range(1 if policy == "SINGLE" else bench.steps):
            nexts = list(bench.children(state))
            if not nexts:
                break
            if policy == "ROLLING_H2":
                state = max(
                    nexts,
                    key=lambda n: state_key(
                        max([n, *bench.children(n)], key=state_key)
                    ),
                )
            else:
                state = max(nexts, key=state_key)
            yield state
        return
    frontier = [bench.root]
    visited = {bench.root.actions}
    for _ in range(bench.steps):
        children = []
        for state in frontier:
            if (
                policy == "BOUNDED_BRANCH"
                and len(set(tokenize(bench.case["query"]))) <= state.score
            ):
                continue
            for child in bench.children(state):
                if child.actions not in visited:
                    visited.add(child.actions)
                    children.append(child)
                    yield child
        frontier = sorted(children, key=state_key, reverse=True)
        if policy == "BEAM":
            frontier = frontier[:2]


def trial(case, competition, policy, steps):
    tracemalloc.start()
    start = perf_counter()
    try:
        bench = Evaluation(case, competition, steps)
        best = max([bench.root, *explore(bench, policy)], key=state_key)
        duration = (perf_counter() - start) * 1000
        _, memory = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    # The selector and its evaluator never inspect the gold spans.
    measured = evidence_coverage(case, best.visible)
    root_measured = evidence_coverage(case, bench.root.visible)
    steps_gold = {
        path: evidence_coverage(case, v.visible)
        for path, v in bench.states.items()
        if v is not None
    }
    return {
        "family": case["family"],
        "policy": policy,
        "step_limit": steps,
        "final_actions": list(best.actions),
        "proxy": best.score,
        "origin_evidence": root_measured,
        "final_evidence": measured,
        "delta": measured - root_measured,
        "latency_ms": round(duration, 4),
        "peak_python_bytes": memory,
        "stop": bench.stopped or "COMPLETE",
        "probes": len(bench.events),
        "candidate_sha256": fingerprint(best.body),
        "final_text": best.body,
        "events": [
            e | {"ex_post_coverage": steps_gold.get(tuple(e["to"]))}
            for e in bench.events
        ],
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("edits", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    cases = json.loads(args.edits.read_text(encoding="utf8"))
    pools = competitors(cases, args.corpus)
    traces = [
        trial(c, pools[c["query_id"]], policy, steps)
        for c, steps, policy in product(cases, EDIT_LIMITS, POLICIES)
    ]
    results = {}
    for steps, policy in product(EDIT_LIMITS, POLICIES):
        rows = [r for r in traces if (r["step_limit"], r["policy"]) == (steps, policy)]
        results[f"{steps}/{policy}"] = {
            "families": len(rows),
            "different_final_documents": sum(bool(r["final_actions"]) for r in rows),
            "positive_tied_negative": [
                sum(r["delta"] == n for r in rows) for n in (1, 0, -1)
            ],
            "elapsed_ms_total": round(sum(r["latency_ms"] for r in rows), 3),
            "peak_python_bytes_max": max(r["peak_python_bytes"] for r in rows),
            "stop_reasons": dict(Counter(r["stop"] for r in rows)),
            "probes": sum(r["probes"] for r in rows),
        }
    write(args.output / "state-traces-private-local.json", traces)
    write(
        args.output / "real-state-planning-build129.json",
        {
            "work_package": "BUILD-129",
            "source": "FROZEN_CMRC_2018_12_FAMILIES",
            "assignments": len(traces),
            "selection_metric": "VISIBLE_TARGET_QUERY_TOKEN_OVERLAP",
            "observed_metric": "REQUIRED_ANSWER_STRING_IN_TARGET_CONTEXT",
            "node_cap": NODE_LIMIT,
            "seconds_per_trial": SECONDS,
            "visible_token_budget": PROXY_BUDGET,
            "result": results,
            "meaning": "EXACT_SOURCE_LAYOUT_ACTIONS_ONLY",
        },
    )


if __name__ == "__main__":
    main()
