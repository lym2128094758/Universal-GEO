"""Exercise the registered retrieval budgets with separate assignment and candidate views."""

import argparse
import json
from collections import Counter
from itertools import product
from pathlib import Path
from time import perf_counter

from geo.build_lab.contracts import REVISION
from geo.build_planning.local_evaluation import BUDGETS
from geo.build_strategy import fingerprint
from geo.experiments.local_pilot_retrieval import LocalIndex, rank
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding
from scripts.evaluate_real119 import (
    METHODS,
    VIEWS,
    competitors,
    evidence_coverage,
    shown,
    version,
)
from scripts.retrieval_compare099 import SPLITS, pool
from scripts.run_pipeline099 import offline_database, write

UNOBSERVED = {
    "independent_rerank": None,
    "semantic_complete_answer_support": None,
    "independent_fact_accuracy": None,
    "qualifier_retention_human": None,
    "B_reindex_target_adoption": None,
    "citation_correctness_human": None,
    "platform_entity_visibility": None,
    "human_answer_quality": None,
    "currency_cost": None,
    "longterm_stability": None,
}


def build_index(model, db, cases, pools, arm, split):
    documents = {}
    for case in cases:
        key = case["query_id"]
        candidate = version(case, arm)
        selected = case["source"] if candidate is None else candidate
        family = {"competitors": {label: value for label, value in pools[key].items()}}
        documents[key] = pool(family, selected, split)
    corpus = {data for docs in documents.values() for data in docs.values()}
    corpus.update(c["query"] for c in cases)
    with db.begin() as connection:
        index = LocalIndex(connection, model, corpus, storage="vector")
        rankings = {
            c["query_id"]: rank(c["query"], documents[c["query_id"]], index)
            for c in cases
        }
        return (
            documents,
            rankings,
            {
                "snapshot_sha256": index.snapshot,
                "vectors": len(corpus),
                "index_seconds": round(index.embedding_seconds, 6),
            },
        )


def measurements(case, documents, ranking, budget):
    correct_rank = None
    evidence_top_five = False
    answer_strings = {case["source"][a:b] for a, b in case["answer_spans"]}
    for row in ranking:
        key = row["key"]
        if key.startswith("target/"):
            correct_rank = row["rank"] if correct_rank is None else correct_rank
            if row["rank"] <= 5:
                evidence_top_five |= any(
                    answer in documents[key] for answer in answer_strings
                )
    renamed = {k.replace("target/", "T/", 1): v for k, v in documents.items()}
    order = [x["key"].replace("target/", "T/", 1) for x in ranking[:5]]
    offered, used = shown(renamed, order, budget)
    return {
        "article_top_five": bool(correct_rank and correct_rank <= 5),
        "evidence_passage_top_five": evidence_top_five,
        "best_target_rank": correct_rank,
        "necessary_evidence_any_exact": evidence_coverage(case, offered),
        "visible_tokens": used,
    }


def evaluate(model, db, cases, pools):
    matrix = {}
    snapshots = {}
    baseline_matrices = {}
    for arm, split in product(VIEWS, SPLITS):
        if arm == "QWEN_FULL":
            if any(version(c, arm) is not None for c in cases):
                raise ValueError(
                    "frozen full rewrite arm unexpectedly contains passed edits"
                )
            documents, rankings, snapshot = baseline_matrices[split]
            snapshots[f"{arm}/{split}"] = {
                "shared_no_op_index": True,
                "source_commitment": snapshot,
            }
        else:
            documents, rankings, snapshot = build_index(
                model, db, cases, pools, arm, split
            )
            snapshots[f"{arm}/{split}"] = snapshot
            if arm == "NO_OP":
                baseline_matrices[split] = (documents, rankings, snapshot)
        for case in cases:
            key = case["query_id"]
            original, text = case["source"], version(case, arm)
            for method, budget in product(METHODS, BUDGETS):
                observed = measurements(
                    case, documents[key], rankings[key][method], budget
                )
                matrix[(key, arm, split, method, budget)] = {
                    "family": case["family"],
                    "source_length": len(original),
                    "selected_sha256": fingerprint(original if text is None else text),
                    "true_change": text is not None and text != original,
                    "wp13_observed": arm != "NO_OP",
                    "rule_verdict": case["runs"][arm].get("verdict"),
                    "original_fallback": text is None,
                    "assigned": observed,
                    "verified_candidate": observed
                    if text is not None and text != original
                    else None,
                }
    return matrix, snapshots


def paired(matrix, keys, arm, split, method, budget):
    outcomes = []
    for key in keys:
        base = matrix[(key, "NO_OP", split, method, budget)]["assigned"][
            "necessary_evidence_any_exact"
        ]
        current = matrix[(key, arm, split, method, budget)]
        observation = current["assigned"]["necessary_evidence_any_exact"]
        outcomes.append({"baseline": base, "delta": observation - base, **current})
    return {
        "assigned": len(outcomes),
        "assigned_up_equal_down": [
            sum(row["delta"] == n for row in outcomes) for n in (1, 0, -1)
        ],
        "headroom": sum(row["baseline"] < 1 for row in outcomes),
        "ceiling": sum(row["baseline"] == 1 for row in outcomes),
        "checked_changed": sum(row["true_change"] for row in outcomes),
        "candidate_missing": sum(row["verified_candidate"] is None for row in outcomes),
        "original_fallback": sum(row["original_fallback"] for row in outcomes),
        "changed_up_equal_down": [
            sum(row["delta"] == n and row["true_change"] for row in outcomes)
            for n in (1, 0, -1)
        ],
        "rule_verdicts": dict(
            Counter(row["rule_verdict"] or "ABSENT" for row in outcomes)
        ),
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
    root = (
        Path.home()
        / ".cache/huggingface/hub/models--gpahal--bge-m3-onnx-int8/snapshots"
        / REVISION
    )
    model = LocalOnnxEmbedding(
        root / "model_quantized.onnx",
        root / "tokenizer.json",
        provider_version=REVISION,
    )
    start = perf_counter()
    try:
        with offline_database() as database:
            matrix, snapshots = evaluate(model, database, cases, pools)
    finally:
        model.close()
    keys = [c["query_id"] for c in cases]
    results = {
        f"{split}/{method}/{budget}": {
            arm: paired(matrix, keys, arm, split, method, budget)
            for arm in VIEWS
            if arm != "NO_OP"
        }
        for split, method, budget in product(SPLITS, METHODS, BUDGETS)
    }
    write(
        args.output / "all-assigned-and-verified-private-local.json",
        [
            {
                "query": key,
                "arm": arm,
                "split": split,
                "method": method,
                "budget": budget,
                **row,
            }
            for (key, arm, split, method, budget), row in matrix.items()
        ],
    )
    write(
        args.output / "joint-metrics-build127.json",
        {
            "work_package": "BUILD-127",
            "scope": "GEO_REAL_V2_FROZEN_OFFLINE_RETRIEVAL",
            "families": len({c["family"] for c in cases}),
            "assigned_rows": len(matrix),
            "variants": results,
            "snapshot_receipts": snapshots,
            "isolated_seconds": round(perf_counter() - start, 4),
            "metrics_unobserved_in_this_run": UNOBSERVED,
            "E4_and_E5_evidence": "BUILD-119",
        },
    )


if __name__ == "__main__":
    main()
