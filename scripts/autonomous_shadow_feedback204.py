"""Assess shadow value estimates when only actual paired lexical effects are available."""

import argparse
import json
from datetime import datetime, timedelta
from pathlib import Path

from geo.build_learning.paired_feedback import (
    Feedback,
    observed_values,
    point_in_time,
    serialize,
)
from geo.build_strategy import fingerprint
from scripts.run_pipeline099 import write


def make_rows(records, *, decided, settled):
    rows = []
    for record in records:
        case = record["case"]
        for option in record["legal"]:
            rows.append(
                Feedback(
                    case["family"],
                    case["sha256"],
                    option["proposal"]["operation"],
                    decided,
                    decided,
                    settled,
                    settled + timedelta(days=30),
                    record["original_observation"],
                    option["gold_coverage"],
                    option["proposal"]["changed_characters"],
                    "LOCAL_LEXICAL",
                )
            )
    return rows


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("input", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--decided", required=True, type=datetime.fromisoformat)
    parser.add_argument("--settled", required=True, type=datetime.fromisoformat)
    parser.add_argument("--aggregate", type=Path)
    args = parser.parse_args()
    source = json.loads(args.input.read_text(encoding="utf8"))
    groups = sorted({r["case"]["family"] for r in source}, key=fingerprint)
    test = set(groups[len(groups) // 3 :])
    rows = make_rows(source, decided=args.decided, settled=args.settled)
    eligible = point_in_time(
        rows, before=args.settled + timedelta(seconds=1), exclude_families=test
    )
    prior = observed_values(eligible)
    by_action = {r["operation"]: r["family_weighted_mean"] for r in prior}
    outcomes = []
    for record in source:
        if record["case"]["family"] not in test:
            continue
        options = record["legal"]
        chosen = next(
            (r for r in options if by_action.get(r["proposal"]["operation"], 0) > 0),
            None,
        )
        start = record["original_observation"]
        actual = chosen["gold_coverage"] if chosen else start
        outcomes.append(
            {
                "family": record["case"]["family"],
                "routed": bool(chosen),
                "observed_delta": actual - start,
            }
        )
    args.out.mkdir(parents=True, exist_ok=True)
    write(
        args.out / "feedback-and-evaluation-private-local.json",
        {"records": [serialize(r) for r in rows], "outcomes": outcomes},
    )
    summary = {
        "development_family_slots": len(groups) - len(test),
        "held_out_families": len(test),
        "eligible_training_family_count": len({r.family for r in eligible}),
        "historical_value_independent_rollup": prior,
        "held_out_mean_gain": sum(r["observed_delta"] for r in outcomes)
        / len(outcomes),
        "held_out_selected_edits": sum(r["routed"] for r in outcomes),
        "business_training_rows": 0,
        "counterfactual_propensity_proven": False,
        "assignment": "deterministic research no production writes",
        "training_split_caveat": "family split only from one measured epoch; no distinct evaluation period",
    }
    write(args.out / "aggregate.json", summary)
    if args.aggregate:
        write(args.aggregate, summary)
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
