"""Simulate a randomized research policy on pre-scored safe document layouts."""

import argparse
import json
from pathlib import Path
from random import Random
from statistics import fmean

from scripts.geo_research_runner import store


def evaluate(rows, seed=9205):
    rng = Random(seed)
    output = []
    for r in rows:
        options = [
            {"operation": "NO_OP", "score": r["original_observation"], "cost": 0}
        ]
        options.extend(
            {
                "operation": f"SPLIT_{v['proposal']['start']}",
                "score": v["gold_coverage"],
                "cost": v["proposal"]["changed_characters"],
            }
            for v in r["legal"]
        )
        # Do not use ex-post coverage to define propensities. Orig shares most exposure.
        positive_probability = (
            [1.0]
            if len(options) == 1
            else [0.8] + [0.2 / (len(options) - 1)] * (len(options) - 1)
        )
        selected = rng.choices(range(len(options)), weights=positive_probability, k=1)[
            0
        ]
        picked = options[selected]
        effect = picked["score"] - r["original_observation"]
        output.append(
            {
                "family": r["case"]["family"],
                "mechanism": "OFFLINE_ASSIGNED_RANDOMIZATION",
                "policy_candidates": [
                    {"id": o["operation"], "probability": p}
                    for o, p in zip(options, positive_probability, strict=True)
                ],
                "selected": picked["operation"],
                "recorded_propensity": positive_probability[selected],
                "settled_literal_gain": effect,
                "policy_live": False,
            }
        )
    return output


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("source", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--aggregate", type=Path)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    rows = evaluate(json.loads(args.source.read_text(encoding="utf8")))
    report = {
        "independent_families": len(rows),
        "no_production_exposures": True,
        "probability_sums_verified": all(
            abs(sum(i["probability"] for i in r["policy_candidates"]) - 1) < 1e-10
            for r in rows
        ),
        "shadow_non_noop_assignments": sum(r["selected"] != "NO_OP" for r in rows),
        "fully_settled_lexical_candidate_table": True,
        "offline_realized_mean_gain": fmean(r["settled_literal_gain"] for r in rows),
        "unobserved_off_policy_platform_effect": None,
        "propensity_for_historical_deterministic_decisions": None,
    }
    store(args.out / "propensity-private-local.json", rows)
    store(args.out / "aggregate.json", report)
    if args.aggregate:
        store(args.aggregate, report)
    print(json.dumps(report))


if __name__ == "__main__":
    main()
