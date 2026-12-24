"""Evaluate sealed Pilot-002 historical data. Never pass these metrics to planning."""

import argparse
import json
from collections import Counter
from pathlib import Path

from geo.build_audit import DEFAULT, candidates, digest, rows
from geo.experiments.r1_gain import planning_cues

from .benchmark import export
from .reward import CORE, DIMENSIONS, FROZEN, VERSION, Sample, evaluate, signals


def metrics(original, current, question, experiment, retrieval):
    cues = planning_cues(original, current, question)
    return {
        "quality": 1 - cues["duplicate_ratio"],
        "query": cues["query_match"],
        "extractability": cues["extractability"],
        "fidelity": float(
            experiment[
                "delivered_fact_coverage"
                if experiment["arm"] == "A"
                else "raw_fact_coverage"
            ]
        ),
        "completeness": cues["fidelity"],
        "visibility": float(retrieval["recall_at_5"])
        if retrieval["recall_at_5"]
        else None,
        "ranking": float(retrieval["mrr"]),
        "budget_coverage": float(retrieval["necessary_fact_coverage"]),
    }


def index(records, keys):
    result = {}
    for item in records:
        if item["pilot"] != "002":
            continue
        key = tuple(item[k] for k in keys)
        if key in result:
            raise ValueError("ambiguous historical join")
        result[key] = item
    return result


def replay(hotfix=DEFAULT):
    experiments = index(
        rows(hotfix / "experiment_results.csv"), ("family", "query", "arm")
    )
    retrieval = index(
        rows(hotfix / "13_检索评价/primary.csv"),
        ("family", "query_id", "arm", "artifact"),
    )
    results = []
    for item in candidates(hotfix):
        family, q, arm = item["family"], item["query"], item["arm"]
        original, current, question = item["original"], item["raw"], item["question"]
        exp = experiments[family, q, arm]
        ab = retrieval[family, q, "A", "delivered"]
        target = retrieval[family, q, arm, "raw"]
        if any(
            (r["budget"], r["split"], r["ranker"]) != ("256", "structure", "rrf")
            for r in (ab, target)
        ):
            raise ValueError("measurement scope changed")
        scope = f"Pilot002/{family}/{q}/rrf/structure/256"
        base_metrics = metrics(
            original, original, question, experiments[family, q, "A"], ab
        )
        now_metrics = metrics(original, current, question, exp, target)
        base = Sample(digest(original), scope, base_metrics, "HISTORICAL_RULE", "PASS")
        gate = {"PASS": "PASS", "REVIEW_REQUIRED": "REVIEW", "BLOCKED": "BLOCKED"}[
            item["status"]
        ]
        cand = Sample(
            digest(current),
            scope,
            now_metrics,
            "HISTORICAL_RULE",
            gate,
            {"condition": float(exp["raw_condition_retention"])},
        )
        flags = signals(original, current)
        if exp["raw_support"] != "True":
            flags.append("SUPPORT_UNRESOLVED")
        if now_metrics["fidelity"] < base_metrics["fidelity"]:
            flags.append("FACT_COVERAGE_LOSS")
        ink = float(exp["ink_points"])
        edits = float(exp["raw_edit_ratio"])
        cost = 0.25 * edits + 0.002 * ink + 0.01 * int(exp["calls"])
        comparison = evaluate(base, cand, costs=[cost], flags=flags, concave=True)
        row = {
            "family": family,
            "query_id": q,
            "arm": arm,
            "history_status": item["status"],
            "gate": comparison["gate"],
            "evidence": cand.evidence,
            "reasons": "|".join(comparison["reasons"]),
            "ink": ink,
            "edit_ratio": edits,
            "missing": "|".join(comparison["missing"]),
            "gain": comparison["content"],
            "net": comparison["net"],
        }
        for k in DIMENSIONS:
            a = 0 if k == "cost" else base_metrics.get(k)
            b = cost if k == "cost" else now_metrics.get(k)
            row[k] = b
            row[f"base_{k}"] = a
            row[f"delta_{k}"] = None if a is None or b is None else b - a
        results.append(row)
    if len(results) != 112:
        raise ValueError("incomplete pilot replay")
    return results


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("output", type=Path)
    parser.add_argument("--hotfix", type=Path, default=DEFAULT)
    args = parser.parse_args()
    args.output.mkdir(exist_ok=True, parents=True)
    results = replay(args.hotfix)
    export(args.output / "historical.csv", results)
    summary = {
        "version": VERSION,
        "count": len(results),
        "arms": Counter(x["arm"] for x in results),
        "gate": Counter(x["gate"] for x in results),
        "flags": Counter(k for x in results for k in x["reasons"].split("|") if k),
        "families": len({x["family"] for x in results}),
        "duplicates_retained": [
            f"{x['family']}/{x['query_id']}"
            for x in results
            if x["history_status"] == "PASS" and "DUPLICATE_CLAIM" in x["reasons"]
        ],
    }
    print(summary)
    for name, doc in (
        ("summary", summary),
        ("registry", {"frozen": FROZEN, "core": CORE, "dimensions": DIMENSIONS}),
    ):
        (args.output / f"{name}.json").write_text(
            json.dumps(doc, ensure_ascii=False, indent=2), encoding="utf-8"
        )


if __name__ == "__main__":
    main()
