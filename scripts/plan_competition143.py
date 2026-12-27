"""Audit combination constraints and replay search on an untouched excerpt freeze."""

import argparse
import heapq
import json
from collections import Counter, defaultdict
from pathlib import Path
from random import Random
from statistics import fmean
from time import perf_counter

from geo.application.hybrid_retrieval import tokenize
from geo.build_strategy import catalog, fingerprint
from geo.experiments.paired_research import contrast
from scripts.evaluate_real119 import evidence_coverage
from scripts.plan_real_layout129 import (
    NODE_LIMIT,
    PROXY_BUDGET,
    SECONDS,
    Evaluation,
    explore,
    state_key,
)
from scripts.run_local_patch118 import options, read_jsonl
from scripts.run_pipeline099 import write

COMBOS = {
    "conclusion_summary": ("OP_01A", "OP_02B"),
    "summary_parameter_table": ("OP_02B", "OP_04A"),
    "parameter_table_operating_note": ("OP_04A", "OP_04C"),
    "quantity_condition_citation": ("OP_06A", "OP_08A"),
    "entity_self_contained_paragraph": ("OP_09A", "OP_10C"),
    "qa_applicability_boundary": ("OP_03A", "OP_14A"),
    "heading_summary": ("OP_11A", "OP_02B"),
}
POLICIES = (
    "RANDOM_LEGAL",
    "HISTORICAL_MEAN",
    "HEURISTIC",
    "GREEDY",
    "STATIC_CP_SAT",
    "ROLLING_H2",
    "BEAM",
    "BOUNDED_ASTAR",
    "EXACT_SMALL",
)


def contexts(freeze):
    documents = {r["id"]: r for r in read_jsonl(freeze / "excerpt-targets.jsonl")}
    peers = {
        r["id"]: r["text"] for r in read_jsonl(freeze / "excerpt-competitors.jsonl")
    }
    found = defaultdict(list)
    used = set()
    for question in sorted(
        read_jsonl(freeze / "excerpt-queries.jsonl"), key=lambda r: fingerprint(r["id"])
    ):
        doc = documents[question["adjudicated_target"]]
        mode = question["evaluation_split"]
        if len(found[mode]) >= 14 or doc["family"] in used:
            continue
        choices = options(doc["text"], question["query"])
        competitors = {
            f"C{i}": peers[key]
            for i, key in enumerate(question["baseline_top20"])
            if key in peers
        }
        competitors = dict(list(competitors.items())[:5])
        if len(choices) < 2 or len(competitors) < 5:
            continue
        used.add(doc["family"])
        case = {
            "family": doc["family"],
            "query": question["query"],
            "source": doc["text"],
            "source_sha256": doc["sha256"],
            "answer_spans": question["evidence"],
            "options": choices,
            "baseline_rank": question["baseline_target_rank"],
            "flags": question["challenge_flags"],
        }
        found[mode].append((case, competitors))
    return found


def combination_audit(epa_file):
    registry = catalog()
    operations = {o["operation_id"]: o for o in registry["operations"]}
    recorded = {}
    for name, (first, second) in COMBOS.items():
        a, b = operations[first], operations[second]
        relevant = {a["parent_strategy_id"], b["parent_strategy_id"]}
        hard = second in a["conflicts"] or first in b["conflicts"]
        observed = (
            a["operation_id"] in b["predecessors"]
            or b["operation_id"] in a["predecessors"]
        )
        recorded[name] = {
            "operations": [first, second],
            "runtime_conflict": hard,
            "graph_relations": [
                r
                for r in registry["relations"]
                if r["source"] != r["target"] and {r["source"], r["target"]} == relevant
            ],
            "predecessors": [a["predecessors"], b["predecessors"]],
            "routes": [a["route"], b["route"]],
            "design": "HARD_CONFLICT_BLOCKED"
            if hard
            else (
                "NESTED_IF_ALL_GRANTS_MATCH"
                if observed
                else "INDEPENDENT_CELLS_REQUIRE_ELIGIBLE_SOURCE"
            ),
            "complete_independent_cells": 0,
        }
    if epa_file:
        cases = json.loads(epa_file.read_text(encoding="utf8"))["cases"]
        states = Counter()
        for case in cases:
            for name in ("table", "note"):
                row = case["workbench"].get(name) or case["workbench"].get(name.upper())
                if (
                    isinstance(row, dict)
                    and row["status"] == "PASS"
                    and row["proof"]["status"] == "PASS"
                ):
                    states[f"{name}_proof_pass"] += 1
        recorded["parameter_table_operating_note"]["previous_epa_family_rows"] = len(
            cases
        )
        recorded["parameter_table_operating_note"]["verified_prior_nested_results"] = (
            dict(states)
        )
    return recorded


def bounded_astar(bench):
    ceiling = len(set(tokenize(bench.case["query"])))
    frontier = [(-ceiling, -bench.root.score, (), bench.root)]
    pushed = {()}
    incumbent = bench.root
    while frontier and not bench.stopped:
        upper, _, _, state = heapq.heappop(frontier)
        if -upper < incumbent.score:
            continue
        for child in bench.children(state):
            if child.actions in pushed:
                continue
            pushed.add(child.actions)
            yield child
            incumbent = max(incumbent, child, key=state_key)
            if len(child.actions) < bench.steps and child.score < ceiling:
                heapq.heappush(frontier, (-ceiling, -child.score, child.actions, child))


def zone(position, source_length):
    return min(2, 3 * position // source_length)


def run(case, peers, policy, prior):
    started = perf_counter()
    choices = case["options"]
    selection_view = {
        key: case[key] for key in ("source", "source_sha256", "query", "options")
    }
    bench = Evaluation(selection_view, peers, 2)
    if policy == "RANDOM_LEGAL":
        by_position = list(bench.choices)
        Random(int(fingerprint(case["family"])[:8], 16)).shuffle(by_position)
        state, states = bench.root, []
        for boundary in by_position[: bench.steps]:
            child = bench.transition(state, boundary)
            if child is not None:
                state = child
                states.append(state)
    elif policy in {"HEURISTIC", "HISTORICAL_MEAN"}:
        if policy == "HEURISTIC":
            positions = [r["boundary"] for r in choices]
        else:
            original_order = {r["boundary"]: i for i, r in enumerate(choices)}
            positions = sorted(
                bench.choices,
                key=lambda at: (
                    -prior.get(zone(at, len(case["source"])), 0),
                    original_order[at],
                ),
            )
        state, states = bench.root, []
        for boundary in positions[: bench.steps]:
            child = bench.transition(state, boundary)
            if child is not None:
                state = child
                states.append(state)
    elif policy == "BOUNDED_ASTAR":
        states = list(bounded_astar(bench))
    else:
        states = list(explore(bench, policy))
    final = max([bench.root, *states], key=state_key)
    # Gold spans are available here, after selection and the frozen safety gate.
    baseline = evidence_coverage(case, bench.root.visible)
    measured = evidence_coverage(case, final.visible)
    return {
        "family": case["family"],
        "policy": policy,
        "baseline": baseline,
        "coverage": measured,
        "positions": final.actions,
        "probes": bench.attempted,
        "stop": bench.stopped or "COMPLETE",
        "elapsed_ms": round((perf_counter() - started) * 1000, 3),
        "source_sha256": case["source_sha256"],
        "final_sha256": fingerprint(final.body),
        "final": final.body,
        "trace": bench.events,
    }


def learning_observations(panels):
    rows = []
    for split, cases in panels.items():
        for case, peers in cases:
            selector = {
                key: case[key]
                for key in ("source", "source_sha256", "query", "options")
            }
            bench = Evaluation(selector, peers, 2)
            baseline = evidence_coverage(case, bench.root.visible)
            for child in bench.children(bench.root):
                position = child.actions[0]
                rows.append(
                    {
                        "family": case["family"],
                        "split": split,
                        "operation": "LOCAL_PUNCTUATION_SPLIT",
                        "strategy": "STR_CORE_0010_RESEARCH_ANALOGUE",
                        "strategy_registered_effect": False,
                        "choice": zone(position, len(case["source"])),
                        "option_position": position,
                        "query_length": len(case["query"]),
                        "length": len(case["source"]),
                        "rank": case["baseline_rank"],
                        "challenge": bool(case["flags"]),
                        "historical_coverage": baseline,
                        "coverage": evidence_coverage(case, child.visible),
                        "cost": 2,
                        "opponents": len(peers),
                        "retriever": "BM25_WP06",
                        "model": None,
                        "platform": None,
                        "industry": None,
                        "citation_rate": None,
                        "intent": "HUMAN_READING_COMPREHENSION",
                        "article_type": "NATURAL_EXCERPT",
                        "layout": "FIXED_PUNCTUATION_SPLIT",
                        "token_budget": PROXY_BUDGET,
                        "facts": "VERIFIED_NO_FACT_INSERTION",
                    }
                )
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--freeze", type=Path, required=True)
    p.add_argument("--epa", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--aggregate", type=Path)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    panels = contexts(args.freeze)
    if not panels["held_out"] or not panels["development"]:
        raise ValueError("missing independent held-out and development search panels")
    learning = learning_observations(panels)
    previous = defaultdict(list)
    for row in learning:
        if row["split"] == "development":
            previous[row["choice"]].append(row["coverage"] - row["historical_coverage"])
    prior = {key: fmean(samples) for key, samples in previous.items()}
    results = [
        run(c, peers, policy, prior)
        for c, peers in panels["held_out"]
        for policy in POLICIES
    ]
    summary = {
        "combinations": combination_audit(args.epa),
        "algorithm_scope": "two verified punctuation edits",
        "oracle_scope": "exact only when all reachable states fit limits",
        "limit": {
            "nodes": NODE_LIMIT,
            "seconds": SECONDS,
            "steps": 2,
            "edit_chars": 4,
            "visible_tokens": PROXY_BUDGET,
        },
        "development_families": len(panels["development"]),
        "held_out_families": len(panels["held_out"]),
        "metrics": {},
        "policy_gold_access": False,
    }
    for policy in POLICIES:
        rows = [r for r in results if r["policy"] == policy]
        summary["metrics"][policy] = contrast(
            {r["family"]: (r["baseline"], r["coverage"]) for r in rows}, seed=9143
        ) | {
            "changed": sum(bool(r["positions"]) for r in rows),
            "elapsed_ms_total": round(sum(r["elapsed_ms"] for r in rows), 3),
            "probes": sum(r["probes"] for r in rows),
            "stops": dict(Counter(r["stop"] for r in rows)),
        }
    write(args.out / "state-traces-private-local.json", results)
    write(args.out / "shadow-input-private-local.json", learning)
    write(args.out / "aggregate.json", summary)
    if args.aggregate:
        write(args.aggregate, summary)


if __name__ == "__main__":
    main()
