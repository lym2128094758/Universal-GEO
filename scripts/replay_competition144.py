"""Replay retrieval effects in a time-bounded, read-only shadow cohort."""

import argparse
import json
from collections import Counter, defaultdict
from datetime import UTC, datetime, timedelta
from math import sqrt
from pathlib import Path
from statistics import fmean, stdev

from geo.build_lifecycle import apply_event, profiles
from geo.build_lifecycle.drift import monitor
from geo.build_strategy import fingerprint
from geo.experiments.paired_research import contrast
from scripts.run_pipeline099 import write

POLICIES = ("NO_OP", "DEV_MEAN", "SHRUNK_CONTEXT", "NEAREST", "EMPIRICAL_LCB")
SHRINK_FAMILIES = 5
NEIGHBORS = 5


def group_rows(rows):
    grouped = defaultdict(list)
    for row in rows:
        grouped[row["family"]].append(row)
    return grouped


def reward(row):
    return row["coverage"] - row["historical_coverage"]


def observations(rows, choice=None):
    return [
        fmean(reward(r) for r in family if choice is None or r["choice"] == choice)
        for family in group_rows(rows).values()
        if any(choice is None or r["choice"] == choice for r in family)
    ]


def distance(left, right):
    return (
        abs(left["query_length"] - right["query_length"]) / 10
        + abs(left["length"] - right["length"]) / 500
        + abs((left["rank"] or 100) - (right["rank"] or 100)) / 10
        + int(left["challenge"] != right["challenge"])
        + int(left["historical_coverage"] != right["historical_coverage"])
    )


def predict(policy, row, train):
    zone = row["choice"]
    population = observations(train, zone)
    if not population:
        return None
    estimate = fmean(population)
    if policy == "DEV_MEAN":
        return estimate
    if policy == "SHRUNK_CONTEXT":
        values = observations(
            [
                past
                for past in train
                if past["challenge"] == row["challenge"]
                and past["historical_coverage"] == row["historical_coverage"]
            ],
            zone,
        )
        return (sum(values) + SHRINK_FAMILIES * estimate) / (
            len(values) + SHRINK_FAMILIES
        )
    if policy == "NEAREST":
        by_family = group_rows([past for past in train if past["choice"] == zone])
        neighbors = [
            min(family, key=lambda past: (distance(row, past), past["option_position"]))
            for family in by_family.values()
        ]
        neighbors.sort(
            key=lambda past: (distance(row, past), fingerprint(past["family"]))
        )
        return fmean(reward(past) for past in neighbors[:NEIGHBORS])
    if policy == "EMPIRICAL_LCB":
        if len(population) < 2 or stdev(population) == 0:
            return None
        return estimate - 1.96 * stdev(population) / sqrt(len(population))
    raise ValueError("shadow policy not registered")


def frozen_decisions(policy, rows, train):
    result = []
    for family, choices in sorted(group_rows(rows).items()):
        control = choices[0]["historical_coverage"]
        visible = [
            {key: v for key, v in choice.items() if key != "coverage"}
            for choice in choices
        ]
        scored = (
            [(predict(policy, row, train), row["option_position"]) for row in visible]
            if policy != "NO_OP"
            else []
        )
        positive = [
            (score, position)
            for score, position in scored
            if score is not None and score > 0
        ]
        picked = (
            max(positive, key=lambda pair: (pair[0], -pair[1])) if positive else None
        )
        treated = next(
            (r for r in choices if picked and r["option_position"] == picked[1]), None
        )
        result.append(
            {
                "family": family,
                "policy": policy,
                "control": control,
                "observed": treated["coverage"] if treated else control,
                "chose_edit": treated is not None,
                "candidate_estimates": scored,
            }
        )
    return result


def summarize(rows):
    return contrast(
        {r["family"]: (r["control"], r["observed"]) for r in rows}, seed=9144
    ) | {"selected_modified_article": sum(r["chose_edit"] for r in rows)}


def run(rows, at):
    by_split = defaultdict(list)
    for row in rows:
        by_split[row["split"]].append(row)
    if set(by_split) != {"development", "held_out"}:
        raise ValueError("bound development and held-out partitions are required")
    development = group_rows(by_split["development"])
    test = group_rows(by_split["held_out"])
    if development.keys() & test.keys() or len(development) < 4:
        raise ValueError("shadow evaluation requires disjoint source families")
    fit_order = sorted(development, key=fingerprint)
    cut = max(2, len(fit_order) * 2 // 3)
    fit = [row for family in fit_order[:cut] for row in development[family]]
    validation = [row for family in fit_order[cut:] for row in development[family]]
    frozen = {
        "train": sorted({r["family"] for r in fit}),
        "validation": sorted({r["family"] for r in validation}),
        "test": sorted(test),
        "shadow_policy_roster": POLICIES,
        "settled_at": at.isoformat(),
        "expiry": (at + timedelta(days=30)).isoformat(),
        "change_production_weights": False,
        "allow_promotion": False,
    }
    scores, traces = {}, []
    for policy in POLICIES:
        for label, data in (("validation", validation), ("test", by_split["held_out"])):
            results = frozen_decisions(policy, data, fit)
            scores.setdefault(label, {})[policy] = summarize(results)
            traces.extend(r | {"split": label} for r in results)

    reference = observations(fit)
    held = observations(by_split["held_out"])
    try:
        drift = {"status": "EXPLORATORY", "results": monitor(reference, held)}
    except ValueError:
        drift = {
            "status": "INSUFFICIENT_FAMILIES_OR_VARIANCE",
            "reference_families": len(reference),
            "observed_families": len(held),
        }

    # Registry profiles and scanner stay isolated, with no observe or transition event.
    initial = profiles(scope="competition-shadow", at=at.isoformat())
    scanned = [
        apply_event(row, {"type": "scan", "at": at.isoformat()}) for row in initial
    ]
    if any(
        a["status"] != b["status"] or b["production_enabled"]
        for a, b in zip(initial, scanned, strict=True)
    ):
        raise ValueError("shadow scan unexpectedly changed strategy deployment")
    counts = Counter(
        ("positive" if reward(r) > 0 else "negative" if reward(r) < 0 else "neutral")
        for r in fit
    )
    summary = {
        "mode": "OFFLINE_SHADOW_LOCAL_RETRIEVAL",
        "observed_training_source": "verified single punctuation edits",
        "registered_strategy_effect_training": 0,
        "business_training_imports": 0,
        "production_weight_writes": 0,
        "authority_commits": 0,
        "policy_scores": scores,
        "observed_training_edit_outcomes": dict(counts),
        "train_families": len(frozen["train"]),
        "validation_families": len(frozen["validation"]),
        "test_families": len(frozen["test"]),
        "snapshot_clock": frozen["settled_at"],
        "expiry": frozen["expiry"],
        "evidence": "verified local context, observed answer adoption absent",
        "combination_effect": None,
        "drift": drift,
        "lifecycle_profiles": len(scanned),
        "lifecycle_states": dict(Counter(row["status"] for row in scanned)),
    }
    return frozen, traces, summary


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--input", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--as-of", required=True)
    p.add_argument("--aggregate", type=Path)
    args = p.parse_args()
    at = datetime.fromisoformat(args.as_of)
    if at.tzinfo is None or at.utcoffset() != timedelta(0):
        raise ValueError("snapshot requires a UTC timestamp")
    at = at.astimezone(UTC)
    rows = json.loads(args.input.read_text(encoding="utf8"))
    frozen, traces, summary = run(rows, at)
    args.out.mkdir(parents=True, exist_ok=True)
    write(
        args.out / "shadow-replay-private-local.json",
        {"freeze": frozen, "decisions": traces, "records": rows},
    )
    write(args.out / "aggregate.json", summary)
    if args.aggregate:
        write(args.aggregate, summary)


if __name__ == "__main__":
    main()
