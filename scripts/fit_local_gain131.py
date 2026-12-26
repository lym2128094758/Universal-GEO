"""Fit conservative local split-effect estimates using disjoint development families."""

import argparse
import json
from collections import Counter
from pathlib import Path
from random import Random
from statistics import fmean
from time import perf_counter

from geo.application.hybrid_retrieval import tokenize
from geo.build_planning.reward import Sample, evaluate, frontier
from geo.build_strategy import fingerprint
from geo.experiments.local_pilot_retrieval import rank
from scripts.evaluate_real119 import evidence_coverage, indexed_passages, shown
from scripts.run_local_patch118 import assessed, options, patch, read_jsonl
from scripts.run_pipeline099 import write

SEED = 131
DEV_FAMILIES = 24
MIN_NEIGHBORS = 6
BUDGET = 256
BOUND = 0.05
MARGIN = 0.0
OBSERVED_DIMENSIONS = {
    "document_hit",
    "document_rank",
    "necessary_evidence_literal",
    "edit_cost_characters",
    "inference_cost_ms",
}
METRICS = (
    "document_hit",
    "document_rank",
    "independent_rerank",
    "necessary_evidence_literal",
    "semantic_complete_answer_support",
    "independent_fact_accuracy",
    "condition_retention",
    "answer_content_adoption",
    "source_citation",
    "citation_accuracy",
    "effective_brand_visibility",
    "edit_cost_characters",
    "inference_cost_ms",
    "long_term_stability",
)


def query_terms(text):
    return {x for x in tokenize(text) if len(x) >= 2}


def source_registry(dataset):
    documents = {
        row["id"]: row
        for row in read_jsonl(dataset / "documents.jsonl")
        if row["dataset"] == "cmrc"
    }
    spans = {
        (row["query_id"], row["document_id"]): row["source_answer_spans"]
        for row in read_jsonl(dataset / "qrels.jsonl")
        if row["annotation_kind"] == "CMRC_CONTEXT_ASSOCIATION"
        and row["source_answer_spans"]
    }
    return documents, spans


def development(dataset, original_test):
    documents, spans = source_registry(dataset)
    chosen = []
    seen = {case["family"] for case in original_test}
    windows = read_jsonl(dataset / "queries.jsonl")
    for q in sorted(windows, key=lambda r: fingerprint(f"{SEED}|{r['id']}")):
        if (
            q["dataset"] != "cmrc"
            or q["group_split"] != "dev"
            or q["upstream_split"] != "dev"
        ):
            continue
        if len(q["positive_document_ids"]) != 1:
            continue
        (doc_id,) = q["positive_document_ids"]
        item = documents[doc_id]
        text = item["text"]
        available = options(text, q["query"])
        if (
            item["family"] in seen
            or not 260 <= len(text) <= 1050
            or not available
            or not spans.get((q["id"], doc_id))
        ):
            continue
        seen.add(item["family"])
        chosen.append(
            {
                "family": item["family"],
                "source": text,
                "source_sha256": item["sha256"],
                "query": q["query"],
                "query_id": q["id"],
                "options": available,
                "answer_spans": spans[q["id"], doc_id],
            }
        )
        if len(chosen) == DEV_FAMILIES:
            return chosen, documents
    raise ValueError("too few independent development families")


def comparison_pool(case, candidates):
    terms = query_terms(case["query"])
    ordered = sorted(
        candidates, key=lambda row: (-len(terms & row["terms"]), row["id"])
    )
    seen = set()
    corpus = {}
    for row in ordered:
        if row["family"] in seen:
            continue
        seen.add(row["family"])
        corpus[f"C{len(corpus) + 1}"] = row["text"]
        if len(corpus) == 8:
            return corpus
    raise ValueError("insufficient fixed competition")


def measure(case, document, competitors):
    docs = indexed_passages(document, competitors)
    hits = rank(case["query"], docs, None)["bm25"]
    visible, _ = shown(docs, [r["key"] for r in hits[:5]], BUDGET)
    position = next((r["rank"] for r in hits if r["key"].startswith("T/")), None)
    return {
        "document_hit": position is not None and position <= 5,
        "document_rank": position,
        "necessary_evidence_literal": evidence_coverage(case, visible),
    }


def execute(case, candidates):
    competition = comparison_pool(case, candidates)
    start = perf_counter()
    candidate, operations = patch(
        "DETERMINISTIC_SPLIT", case["source"], case["options"][0]
    )
    checked = assessed(case, candidate, operations)
    elapsed = round((perf_counter() - start) * 1000, 5)
    base = measure(case, case["source"], competition)
    modified = (
        measure(case, candidate, competition) if checked["verdict"] == "PASS" else base
    )
    empty = dict.fromkeys(METRICS)
    return {
        "family": case["family"],
        "verdict": checked["verdict"],
        "before": empty | base,
        "after": empty
        | modified
        | {
            "edit_cost_characters": 2 if checked["verdict"] == "PASS" else 0,
            "inference_cost_ms": None,
        },
        "execution_and_verification_ms": elapsed,
        "gain": modified["necessary_evidence_literal"]
        - base["necessary_evidence_literal"],
    }


def feature(case):
    return {
        "length_group": "260_459" if len(case["source"]) < 460 else "460_1050",
        "terms": query_terms(case["query"]),
    }


def posterior(deltas, seed):
    """Dirichlet posterior over paired loss, no-change and gain, with fixed weak prior."""
    counts = Counter(deltas)
    rng = Random(seed)
    samples = []
    for _ in range(4000):
        loss, tie, gain = (rng.gammavariate(counts[v] + 1, 1) for v in (-1, 0, 1))
        samples.append((gain - loss) / (loss + tie + gain))
    samples.sort()
    return {
        "mean": (counts[1] - counts[-1]) / (len(deltas) + 3),
        "lower_95_one_sided": samples[int(len(samples) * BOUND)],
        "observed_dev_families": len(deltas),
    }


def predict(train, test_features, index):
    family = test_features["length_group"]
    terms = test_features["terms"]
    broad = [m for _, m in train]
    peers = [m for f, m in train if f["length_group"] == family]
    neighbors = sorted(train, key=lambda row: -len(terms & row[0]["terms"]))[
        :MIN_NEIGHBORS
    ]
    neighbor_values = [m for _, m in neighbors]
    return {
        "global": posterior(broad, SEED + index),
        "length_shrunk": posterior(peers, SEED + index)
        if len(peers) >= MIN_NEIGHBORS
        else None,
        "nearest_query": posterior(neighbor_values, SEED + index)
        if len(neighbors) == MIN_NEIGHBORS
        else None,
    }


def pareto_experiment(records):
    def metrics(entry):
        rank = entry["document_rank"]
        return {
            "budget_coverage": entry["necessary_evidence_literal"],
            "ranking": 1 / rank if rank else 0.0,
        }

    results = Counter()
    for row in records:
        base = Sample(
            "original", row["family"], metrics(row["before"]), "LOCAL_PROXY", "PASS"
        )
        edit = Sample(
            "paragraph_split",
            row["family"],
            metrics(row["after"]),
            "LOCAL_PROXY",
            row["verdict"],
        )
        original = evaluate(base, base, costs=[0.0])
        edited = evaluate(base, edit, costs=[row["after"]["edit_cost_characters"] / 20])
        sqrt_value = evaluate(
            base, edit, costs=[row["after"]["edit_cost_characters"] / 20], concave=True
        )
        for values, name in ((edited, "linear"), (sqrt_value, "concave")):
            results[f"{name}_positive_net"] += (
                values["net"] is not None and values["net"] > 0
            )
        active, _ = frontier(
            [original, edited], floors={"budget_coverage": 0}, cost_limit=0.1
        )
        results["edited_pareto_eligible"] += edited in active
        results["baseline_pareto_eligible"] += original in active
    return dict(results)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("test_panel", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    test = json.loads(args.test_panel.read_text(encoding="utf8"))
    dev, sources = development(args.corpus, test)
    excluded = {c["family"] for c in dev + test}
    competition = {
        key: [
            row | {"terms": query_terms(row["text"])}
            for row in sources.values()
            if row["group_split"] == key
            and row["family"] not in excluded
            and 160 <= len(row["text"]) <= 1100
        ]
        for key in ("dev", "test")
    }
    dev_result = [execute(c, competition["dev"]) for c in dev]
    train = [(feature(c), r["gain"]) for c, r in zip(dev, dev_result, strict=True)]
    forecasts = [
        {"family": case["family"], "methods": predict(train, feature(case), i)}
        for i, case in enumerate(test)
    ]
    write(args.output / "forecast-before-test-private-local.json", forecasts)
    test_result = [execute(c, competition["test"]) for c in test]
    check = {}
    for method in ("global", "length_shrunk", "nearest_query"):
        paired = [
            (f["methods"][method], y)
            for f, y in zip(forecasts, test_result, strict=True)
            if f["methods"][method] is not None
        ]
        check[method] = {
            "families": len(paired),
            "mean_absolute_error": fmean(abs(r["mean"] - y["gain"]) for r, y in paired)
            if paired
            else None,
            "conservative_positive_recommendations": sum(
                r["lower_95_one_sided"] > MARGIN and y["verdict"] == "PASS"
                for r, y in paired
            ),
            "lower_bound_positive_before_gate": sum(
                r["lower_95_one_sided"] > MARGIN for r, _ in paired
            ),
        }
    write(
        args.output / "outcomes-private-local.json",
        {"development": dev_result, "test": test_result},
    )
    write(
        args.output / "gain-calibration-build131.json",
        {
            "work_package": "BUILD-131",
            "scope": "SHADOW_LOCAL_BM25_COVERAGE",
            "dev_families": len(dev),
            "test_families": len(test),
            "overlap": 0,
            "test_up_equal_down": [
                sum(r["gain"] == d for r in test_result) for d in (1, 0, -1)
            ],
            "dev_up_equal_down": [
                sum(r["gain"] == d for r in dev_result) for d in (1, 0, -1)
            ],
            "dimensions": list(METRICS),
            "observed_dimensions": sorted(OBSERVED_DIMENSIONS - {"inference_cost_ms"}),
            "prediction_ablations": check,
            "observed_shadow_pareto": pareto_experiment(test_result),
            "pareto_cost_scale": "2 newline characters / fixed 20 character diagnostic normalization",
            "formal_weights_changed": False,
            "model_type": "DIRICHLET_PAIRED_OUTCOMES_FIXED_PRIOR",
        },
    )


if __name__ == "__main__":
    main()
