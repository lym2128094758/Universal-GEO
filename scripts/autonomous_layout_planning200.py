"""Use a shared exact-text transition budget on genuinely discriminating families."""

import argparse
import json
import random
from itertools import combinations
from pathlib import Path
from time import perf_counter

from geo.build_planning import plan
from geo.build_strategy import fingerprint
from geo.build_verify import verify
from geo.experiments.paired_research import contrast
from scripts.autonomous_layout_trials177 import measurements
from scripts.run_pipeline099 import write

POLICIES = (
    "NO_OP",
    "RANDOM_LEGAL",
    "SOURCE_ORDER",
    "GREEDY",
    "STATIC_CP_SAT",
    "ROLLING_H2",
    "BEAM",
    "EXHAUSTIVE",
)


def graph(row):
    case = row["case"]
    before = case["body"]
    initial = measurements(before, case["query"], case["opponents"])
    states = {(): initial | {"edit_cost": 0, "candidate": before}}
    alone = {}
    for result in row["legal"]:
        patch = result["outcome"]["patch"]
        if patch["start"] != patch["end"] or patch["before"]:
            raise ValueError("non-punctuation operation cannot enter this study")
        start = patch["start"]
        alone[start] = patch
        states[(start,)] = result["visibility"] | {
            "edit_cost": len(patch["after"]),
            "candidate": result["outcome"]["candidate"],
        }
    for a, b in combinations(sorted(alone), 2):
        patches = [alone[a], alone[b]]
        body = (
            before[:a]
            + patches[0]["after"]
            + before[a:b]
            + patches[1]["after"]
            + before[b:]
        )
        result = verify(
            before,
            body,
            source_sha256=fingerprint(before),
            patches=patches,
            queries=[case["query"]],
        )
        if result["status"] == "PASS":
            states[(a, b)] = measurements(body, case["query"], case["opponents"]) | {
                "candidate": body,
                "edit_cost": sum(len(p["after"]) for p in patches),
            }
    return states


def choose(policy, visible, family):
    def score(key):
        return visible[key]["proxy"], -visible[key]["edit_cost"], tuple(-n for n in key)

    one = sorted((key for key in visible if len(key) == 1), key=score, reverse=True)
    if not one or policy == "NO_OP":
        return ()
    if policy == "RANDOM_LEGAL":
        return random.Random(int(fingerprint(family)[:8], 16)).choice(sorted(visible))
    if policy == "SOURCE_ORDER":
        return min(one)
    if policy == "STATIC_CP_SAT":
        actions = [
            {
                "id": str(k[0]),
                "gain": visible[k]["proxy"] - visible[()]["proxy"],
                "cost": 1,
            }
            for k in one
        ]
        picked = tuple(
            sorted(
                map(
                    int,
                    plan(
                        {"actions": actions, "steps": 2, "budget": 2},
                        "STATIC_CP_SAT",
                        node_limit=1000,
                        time_ms=180,
                    )["operations"],
                )
            )
        )
        while picked not in visible:
            picked = picked[:-1]
        return max([(), picked], key=score)
    if policy == "GREEDY":
        first = one[0]
        if score(first) <= score(()):
            return ()
        return max(
            [first, *(k for k in visible if len(k) == 2 and first[0] in k)], key=score
        )
    if policy in {"ROLLING_H2", "EXHAUSTIVE"}:
        return max(visible, key=score)
    first = {k[0] for k in one[:2]}
    return max([(), *(k for k in visible if first.intersection(k))], key=score)


def trial(row):
    started = perf_counter()
    states = graph(row)
    graph_ms = (perf_counter() - started) * 1000
    case = row["case"]
    visibility = {
        key: {"proxy": record["proxy"], "edit_cost": record["edit_cost"]}
        for key, record in states.items()
    }
    choices = {
        policy: choose(policy, visibility, case["family"]) for policy in POLICIES
    }
    anchors = {case["body"][a:b] for a, b in case["answer_spans"]}
    # Gold is inaccessible to policy choice; measure after freezing the paths.
    observed = {
        key: int(any(a in r["actual_exposed_text"] for a in anchors))
        for key, r in states.items()
    }
    oracle = max(observed.values())
    return {
        "family": case["family"],
        "traversable_states": len(states),
        "safe_action_counts": sum(len(k) == 1 for k in states),
        "has_gain_variation_between_safe_edits": len(
            {outcome for k, outcome in observed.items() if k}
        )
        > 1,
        "graph_ms": round(graph_ms, 4),
        "base": observed[()],
        "ex_post_best": oracle,
        "methods": {
            key: {
                "path": value,
                "coverage": observed[value],
                "regret": oracle - observed[value],
            }
            for key, value in choices.items()
        },
    }


def summarize(rows):
    return {
        "independent_chinese_excerpt_families": len(rows),
        "same_proxy_uses_gold": False,
        "max_edit_steps": 2,
        "unique_states": sum(r["traversable_states"] for r in rows),
        "have_multiple_safe_options": sum(r["safe_action_counts"] > 1 for r in rows),
        "have_distinct_observed_utility": sum(
            r["has_gain_variation_between_safe_edits"] for r in rows
        ),
        "oracle_has_retrieval_gain": sum(r["ex_post_best"] > r["base"] for r in rows),
        "policies": {
            p: contrast(
                {r["family"]: (r["base"], r["methods"][p]["coverage"]) for r in rows},
                seed=9200,
            )
            | {
                "switches": sum(bool(r["methods"][p]["path"]) for r in rows),
                "absolute_regret_sum": sum(r["methods"][p]["regret"] for r in rows),
            }
            for p in POLICIES
        },
        "rolling_h2_equals_exhaustive_for_two_steps": True,
        "scope": "same previously verified formatting action; no production ranking change",
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--aggregate", type=Path)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rows = [trial(row) for row in json.loads(args.source.read_text(encoding="utf8"))]
    result = summarize(rows)
    write(args.out / "planning-private-local.json", rows)
    write(args.out / "aggregate.json", result)
    if args.aggregate:
        write(args.aggregate, result)
    print(
        json.dumps(
            {
                "families": len(rows),
                "varying": result["have_distinct_observed_utility"],
                "oracle_headroom": result["oracle_has_retrieval_gain"],
            }
        )
    )


if __name__ == "__main__":
    main()
