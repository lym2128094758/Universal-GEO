"""Summarize frozen panel outcomes and prepare a local, separately keyed review batch."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from random import Random

from geo.build_lab.stats import aggregate
from scripts.retrieval_compare099 import selected_article
from scripts.run_panel105 import PANEL
from scripts.run_pipeline099 import ARMS, write
from scripts.summarize_pipeline099 import controls


def read(path):
    return json.loads(path.read_text(encoding="utf-8-sig"))


def fixed_comparison(csv_path, strata, families, *, verified_candidate):
    selected = {
        (family["article_id"], arm): selected_article(family, arm, verified_candidate)[
            1
        ]
        for family in families
        for arm in ARMS
    }
    provenance_counts = Counter()
    pair_counts = Counter()
    with csv_path.open(encoding="utf-8-sig", newline="") as handle:
        source = csv.DictReader(handle)
        rows = []
        observed = 0
        for row in source:
            observed += 1
            key = row["family"], row["arm"]
            provenance = selected[key]
            if row.get("selection_provenance", provenance) != provenance:
                raise ValueError("retrieval row selection provenance changed")
            provenance_counts[row["arm"], provenance] += 1
            if (
                row["method"] == "rrf"
                and row["split"] == "paragraph"
                and row["budget"] == "256"
            ):
                value = row["unique_evidence_coverage"]
                if value:
                    pair_counts[row["arm"], provenance] += 1
                rows.append(
                    row | {"unique_evidence_coverage": float(value) if value else None}
                )
    panels = {"all": rows}
    for label in sorted(set(strata.values())):
        panels[label] = [r for r in rows if strata[r["family"]] == label]
    result = {}
    for label, panel in panels.items():
        result[label] = aggregate(
            panel, metric="unique_evidence_coverage", arms=list(ARMS), seed=105098
        )["contrasts"]
    ledger = {
        arm: [
            {
                "selection": provenance,
                "assigned_families": sum(
                    method == arm and selection == provenance
                    for (_, method), selection in selected.items()
                ),
                "retrieval_rows": provenance_counts[arm, provenance],
                "primary_observed_queries": pair_counts[arm, provenance],
            }
            for provenance in sorted(
                {
                    selection
                    for (_, method), selection in selected.items()
                    if method == arm
                }
            )
        ]
        for arm in ARMS
    }
    return {"rows": observed, "fixed_primary": result, "selection_ledger": ledger}


def blind_review(cases):
    """Pair generated candidates against the source with a separately kept assignment key."""
    rng = Random(105098)
    comparisons = []
    for case in cases:
        for arm in ARMS[5:]:
            candidate = case["arms"][arm]
            if candidate["status"] == "GENERATED" and candidate.get("candidate"):
                comparisons.append((case, arm, candidate["candidate"]))
    rng.shuffle(comparisons)
    assignments, key = [], []
    for i, (case, arm, candidate) in enumerate(comparisons, 1):
        candidate_side = rng.choice(("A", "B"))
        reference = case["original"]
        item = {
            "review_id": f"R{i:03d}",
            "source": reference,
            "questions": [r["question"] for r in case["queries"]],
            "A": candidate if candidate_side == "A" else reference,
            "B": candidate if candidate_side == "B" else reference,
            "human_labels": None,
        }
        assignments.append(item)
        key.append(
            {
                "review_id": item["review_id"],
                "family": case["article_id"],
                "candidate_side": candidate_side,
                "arm": arm,
            }
        )
    return assignments, key


def summarize(root):
    manifest = read(root / "panel-build105.json")
    cases = read(root / "article-runs-private-local.json")
    if tuple(c["article_id"] for c in cases) != PANEL:
        raise ValueError("candidate run does not match the frozen order")
    if any(set(c["arms"]) != set(ARMS) for c in cases):
        raise ValueError("incomplete model and workbench assignments")
    strata = {r["article_id"]: r["stratum"] for r in manifest["cases"]}
    model = read(root / "model-run-summary.json")
    receipts = defaultdict(dict)
    for arm in ARMS:
        for stratum in sorted(set(strata.values())):
            families = [r for r in cases if strata[r["article_id"]] == stratum]
            subset = [r["arms"][arm] for r in families]
            receipts[arm][stratum] = {
                "assigned": len(subset),
                "execution_status": dict(Counter(r["status"] for r in subset)),
                "verdicts": dict(
                    Counter(
                        r.get("independent") or r.get("verdict") or "NOT_RUN"
                        for r in subset
                    )
                ),
                "retained_with_changes": sum(
                    r["retained"] != f["original"]
                    for r, f in zip(subset, families, strict=True)
                ),
                "preferred_research": sum(
                    r.get("accepted_research", False) for r in subset
                ),
                "passed_distinct_candidates": sum(
                    bool(r.get("candidate"))
                    and (r.get("independent") or r.get("verdict")) == "PASS"
                    and r["candidate"] != f["original"]
                    for r, f in zip(subset, families, strict=True)
                ),
            }
    assignments, key = blind_review(cases)
    write(root / "blind-review-local.json", assignments)
    write(root / "blind-review-key-private-local.json", key)
    runtime = model["runtime"]
    return {
        "work_package": "BUILD-105",
        "scope": "LOCAL_SYNTHETIC_FROZEN_PANEL",
        "families": len(cases),
        "industries": len({r["industry"] for r in cases}),
        "queries": sum(len(r["queries"]) for r in cases),
        "strata": dict(Counter(strata.values())),
        "model_responses_received": model["calls_completed"],
        "model_backend": runtime["backend"] if runtime else None,
        "model_device": runtime["device_requested"] if runtime else None,
        "model_error_type": model["error"],
        "arm_results": dict(receipts),
        "retained": fixed_comparison(
            root / "retained-retrieval-pairs.csv",
            strata,
            cases,
            verified_candidate=False,
        ),
        "verified_candidates": fixed_comparison(
            root / "verified-candidate-retrieval-pairs.csv",
            strata,
            cases,
            verified_candidate=True,
        ),
        "safety_controls": controls(cases, bind_queries=True),
        "human_review_pairs_prepared": len(assignments),
        "independent_human_labels": None,
        "actual_cost": None,
        "platform_effect": None,
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    write(args.output / "panel-summary-build105.json", summarize(args.output))


if __name__ == "__main__":
    main()
