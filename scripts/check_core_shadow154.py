"""Evaluate whether measured cells permit a common-input policy comparison."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from random import Random
from statistics import fmean

from geo.build_strategy import fingerprint
from scripts.run_core_optimization152 import evaluate
from scripts.run_pipeline099 import write

BASELINES = (
    "NO_OP",
    "RANDOM_LEGAL",
    "FIXED_SINGLE",
    "ISSUE_TYPE_RULE",
    "HISTORICAL_MEAN",
)


def verified_options(case):
    seen = set()
    values = []
    source = case["source"]
    for arm in ("D", "F"):
        for r in case["arms"].get(arm, {}).get("studio", {}).get("rounds", []):
            candidate = r.get("text")
            if (
                not candidate
                or candidate == source
                or candidate in seen
                or r["verdict"] != "PASS"
            ):
                continue
            seen.add(candidate)
            score = int(evaluate(candidate, case)["literal_anchor"])
            values.append(
                {
                    "operation": r["operation"],
                    "score": score,
                    "chars": r["evaluation"]["cost"]["kept_path_edit_characters"],
                }
            )
    return values


def choose(policy, options, prior, family):
    if policy == "NO_OP" or not options:
        return None
    if policy == "RANDOM_LEGAL":
        return Random(int(fingerprint(family)[:9], 16)).choice(options)
    if policy == "FIXED_SINGLE":
        return next((r for r in options if r["operation"] == "OP_11A"), None)
    if policy == "ISSUE_TYPE_RULE":
        return min(options, key=lambda r: (r["operation"] != "OP_11A", r["chars"]))
    applicable = [r for r in options if prior.get(r["operation"], 0) > 0]
    return max(applicable, key=lambda r: prior[r["operation"]]) if applicable else None


def check(rows):
    family_traces = []
    histories = defaultdict(list)
    partitions = sorted(rows, key=lambda case: fingerprint(case["family"]))
    cutoff = max(1, len(partitions) // 3)
    fit, holdout = partitions[:cutoff], partitions[cutoff:]
    for case in fit:
        baseline = int(evaluate(case["source"], case)["literal_anchor"])
        for row in verified_options(case):
            histories[row["operation"]].append(row["score"] - baseline)
    historical = {op: fmean(gains) for op, gains in histories.items()}
    for case in holdout:
        options = verified_options(case)
        base = int(evaluate(case["source"], case)["literal_anchor"])
        case_scores = {}
        for policy in BASELINES:
            picked = choose(policy, options, historical, case["family"])
            case_scores[policy] = {
                "selected": picked["operation"] if picked else None,
                "observed_delta": picked["score"] - base if picked else 0,
            }
        family_traces.append(
            {
                "family": case["family"],
                "cohort": case["source_kind"],
                "observed_research_options": len(case["semantic_plan"]["candidates"]),
                "distinct_safe_edits_with_measured_utility": len(options),
                "has_distinct_observed_utility": len({v["score"] for v in options}) > 1,
                "baselines": case_scores,
                "observed_e_verdict": case["arms"].get("E", {}).get("status"),
                "causal_or_platform_effect": None,
                "can_use_business_training": False,
            }
        )
    keyed = Counter(r["cohort"] for r in family_traces)
    summary = {
        "all_independent_families": len(partitions),
        "shadow_fit_families": len(fit),
        "shadow_held_out_families": len(holdout),
        "held_out_cohorts": dict(keyed),
        "simple_baselines": {
            policy: dict(
                Counter(
                    str(r["baselines"][policy]["observed_delta"]) for r in family_traces
                )
            )
            for policy in BASELINES
        },
        "predicted_multiple_opportunities": sum(
            r["observed_research_options"] > 1 for r in family_traces
        ),
        "safe_multi_edit_measurement_ready_families": sum(
            r["distinct_safe_edits_with_measured_utility"] > 1 for r in family_traces
        ),
        "distinct_realized_safe_utility_families": sum(
            r["has_distinct_observed_utility"] for r in family_traces
        ),
        "comparison": "NOT_IDENTIFIED_WITH_CURRENT_PAIRED_MEASUREMENTS",
        "outcome_prediction_advantage": None,
        "production_training_imports": 0,
        "production_weight_updates": 0,
    }
    return family_traces, summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("excerpt", type=Path)
    p.add_argument("full", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--aggregate", type=Path)
    args = p.parse_args()
    rows = []
    for file in (args.excerpt, args.full):
        rows.extend(json.loads(file.read_text(encoding="utf8")))
    local, aggregate = check(rows)
    args.out.mkdir(parents=True, exist_ok=True)
    write(args.out / "shadow-identification-private-local.json", local)
    if args.aggregate:
        write(args.aggregate, aggregate)


if __name__ == "__main__":
    main()
