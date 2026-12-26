"""Audit baseline headroom and changed-candidate estimates within a frozen panel."""

import argparse
import csv
from collections import Counter, defaultdict
from pathlib import Path

from geo.build_lab.stats import aggregate
from scripts.retrieval_compare099 import selected_article
from scripts.run_pipeline099 import ARMS, write
from scripts.summarize_panel105 import read

KEY = ("method", "split", "budget", "family", "query_id")
METRIC = "unique_evidence_coverage"


def measure(rows, families, *, min_families=6):
    frozen = {}
    edits = {}
    for family in families:
        for arm in ARMS:
            _, provenance = selected_article(family, arm, True)
            edits[family["article_id"], arm] = provenance == "VERIFIED_CHANGED"
    for row in rows:
        key = tuple(row[name] for name in KEY)
        arm = row["arm"]
        group = frozen.setdefault(key, {})
        if arm in group:
            raise ValueError("duplicate frozen comparison row")
        value = None if row[METRIC] in ("", None) else float(row[METRIC])
        if value is not None and not 0 <= value <= 1:
            raise ValueError("invalid evidence coverage")
        group[arm] = value
    windows = defaultdict(list)
    for key, receipts in sorted(frozen.items()):
        if set(receipts) != set(ARMS):
            raise ValueError("incomplete comparison arms")
        method, split, budget, family, query = key
        windows[method, split, budget].append((family, query, receipts))
    result = []
    for (method, split, budget), entries in windows.items():
        available = [
            (family, query, row)
            for family, query, row in entries
            if row["G00"] is not None
        ]
        mass = Counter(
            "CEILING" if row["G00"] == 1 else "FLOOR" if row["G00"] == 0 else "INTERIOR"
            for _, _, row in available
        )
        changed = {}
        for arm in ARMS[1:]:
            observed = [
                (family, query, row)
                for family, query, row in available
                if edits[family, arm] and row[arm] is not None
            ]
            n = len({family for family, _, _ in observed})
            proof = {
                "families": n,
                "queries": len(observed),
                "positive_headroom_queries": sum(
                    row["G00"] < 1 for _, _, row in observed
                ),
                "zero_headroom_queries": sum(row["G00"] == 1 for _, _, row in observed),
                "upward_pairs": sum(row[arm] > row["G00"] for _, _, row in observed),
                "downward_pairs": sum(row[arm] < row["G00"] for _, _, row in observed),
                "family_mean": None,
                "ci_95": None,
            }
            if n:
                pairs = [
                    {
                        "platform": "local",
                        "family": family,
                        "query_id": query,
                        "arm": a,
                        METRIC: row[a],
                    }
                    for family, query, row in observed
                    for a in ("G00", arm)
                ]
                contrast = aggregate(
                    pairs, metric=METRIC, arms=["G00", arm], seed=114105
                )["contrasts"][arm]
                proof["family_mean"] = contrast["mean"]
                if n >= min_families:
                    proof["ci_95"] = contrast["ci_95"]
            proof["interval_scope"] = (
                "DESCRIPTIVE_SELECTED_CANDIDATES"
                if n >= min_families
                else "TOO_FEW_VERIFIED_CHANGED_FAMILIES"
            )
            changed[arm] = proof
        result.append(
            {
                "method": method,
                "split": split,
                "budget": int(budget),
                "assigned_queries": len(entries),
                "baseline_missing": len(entries) - len(available),
                "baseline_coverage_mass": dict(mass),
                "baseline_positive_headroom_queries": sum(
                    row["G00"] < 1 for _, _, row in available
                ),
                "changed_candidate_only": changed,
            }
        )
    return result


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("evidence", type=Path)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    families = read(args.evidence / "article-runs-private-local.json")
    with (args.evidence / "verified-candidate-retrieval-pairs.csv").open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        windows = measure(csv.DictReader(stream), families)
    write(
        args.output,
        {
            "work_package": "BUILD-114",
            "scope": "OFFLINE_FROZEN_BUILD105_DESCRIPTIVE",
            "families": len(families),
            "windows": windows,
            "interval_minimum_family_count": 6,
            "platform_effect": None,
        },
    )


if __name__ == "__main__":
    main()
