"""Evaluate local BGE-M3/pgvector, BM25 and RRF on common article versions."""

import argparse
import csv
import json
import tracemalloc
from collections import Counter
from itertools import product
from pathlib import Path
from time import perf_counter

from geo.build_lab.contracts import REVISION
from geo.build_lab.stages import section_chunks
from geo.build_lab.stats import aggregate
from geo.build_planning.local_evaluation import BUDGETS
from geo.experiments.context_packing import Packing, Passage, pack
from geo.experiments.local_pilot_retrieval import LocalIndex, rank
from geo.experiments.pilot001 import ranking_summary
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding
from scripts.run_pipeline099 import ARMS, offline_database, write

SPLITS = ("fixed", "paragraph", "section")
METHODS = ("bm25", "bge_m3_pgvector", "rrf")


def pool(family, body, split):
    full = {"target": body} | family["competitors"]
    result = {}
    for key, text in full.items():
        if split == "section":
            parts = section_chunks(text)
        elif split == "paragraph":
            parts = text.split("\n\n")
        else:
            parts = [text[i : i + 120] for i in range(0, len(text), 120)]
        result.update({f"{key}/{i}": p for i, p in enumerate(parts) if p.strip()})
    return result


def observe(family, group, split, query, docs, index):
    stated = (
        query["required_evidence"] if query["answerability"] != "UNANSWERABLE" else []
    )
    target = {k: v for k, v in docs.items() if k.startswith("target/")}
    grades = {
        k: sum(ev["quote"] in value for ev in stated) for k, value in target.items()
    }
    rankers = rank(query["question"], docs, index)
    for method, ranked in rankers.items():
        ids = [r["key"] for r in ranked]
        retrieved = ranking_summary(ids, {k: v for k, v in grades.items() if v})
        if stated and not any(grades.values()):
            retrieved = {
                key: 0.0 for key in ("hit@1", "hit@3", "recall@3", "ndcg@5", "mrr")
            }
        passages = [
            Passage(
                key, docs[key], role="target" if key.startswith("target/") else "other"
            )
            for key in ids[:5]
        ]
        for budget in BUDGETS:
            packed = pack(passages, budget, Packing.TOKEN_TRUNCATION)
            visible = [
                docs[r["passage_id"]].encode()[: r["passage_byte_span"][1]].decode()
                for r in packed["trace"]
                if r["role"] == "target" and r["passage_byte_span"]
            ]
            found = {
                ev["field"]
                for ev in stated
                if any(ev["quote"] in value for value in visible)
            }
            qualifiers = {
                ev["field"] for ev in stated if ev["field"] in query["qualifier_fields"]
            }
            yield {
                "family": family["article_id"],
                "query_id": query["intent"],
                "industry": family["industry"],
                "platform": "local",
                "arm": group,
                "split": split,
                "method": method,
                "budget": budget,
                "hit_at_1": retrieved.get("hit@1"),
                "hit_at_3": retrieved.get("hit@3"),
                "recall_at_3": retrieved.get("recall@3"),
                "ndcg_at_5": retrieved.get("ndcg@5"),
                "mrr": retrieved.get("mrr"),
                "unique_evidence_coverage": len(found) / len(stated)
                if stated
                else None,
                "required_fact_coverage": len(found) / len(stated) if stated else None,
                "complete_answer_support": int(len(found) == len(stated))
                if stated and query["answerability"] == "SOURCE"
                else None,
                "qualifier_retention": len(found & qualifiers) / len(qualifiers)
                if qualifiers
                else None,
                "observed_context_tokens": packed["used"],
                "visible_target_facts": len(found),
                "required_facts": len(stated),
            }


def selected_article(family, group, verified_candidate):
    receipt = family["arms"][group]
    verdict = receipt.get("independent") or receipt.get("verdict")
    if not verified_candidate:
        return receipt["retained"], "RETAINED"
    candidate = receipt.get("candidate")
    if candidate and verdict == "PASS":
        status = (
            "VERIFIED_UNCHANGED"
            if candidate == family["original"]
            else "VERIFIED_CHANGED"
        )
        return candidate, status
    if candidate:
        status = (
            "UNFINISHED_FALLBACK"
            if receipt["status"] == "UNFINISHED"
            else "UNVERIFIED_FALLBACK"
        )
        return receipt["retained"], status
    if receipt["status"] in ("NOT_RUN", "MODEL_HTTP_FAILURE", "UNFINISHED"):
        return receipt["retained"], "EXECUTION_MISSING_FALLBACK"
    return receipt["retained"], "NO_CANDIDATE_FALLBACK"


def article_for(family, group, verified_candidate):
    return selected_article(family, group, verified_candidate)[0]


def retrieval(families, index=None, *, verified_candidate=False):
    for family, group, split in product(families, ARMS, SPLITS):
        article, provenance = selected_article(family, group, verified_candidate)
        docs = pool(family, article, split)
        for query in family["queries"]:
            for row in observe(family, group, split, query, docs, index):
                yield row | {"selection_provenance": provenance}


def dense_index(db, families, *, verified_candidate=False):
    root = (
        Path.home()
        / ".cache/huggingface/hub/models--gpahal--bge-m3-onnx-int8/snapshots"
        / REVISION
    )
    provider = LocalOnnxEmbedding(
        root / "model_quantized.onnx",
        root / "tokenizer.json",
        provider_version=REVISION,
    )
    corpus = {q["question"] for family in families for q in family["queries"]}
    for family, group, split in product(families, ARMS, SPLITS):
        corpus.update(
            pool(family, article_for(family, group, verified_candidate), split).values()
        )
    with db.begin() as connection:
        try:
            index = LocalIndex(connection, provider, corpus, storage="vector")
            yield (
                index,
                {
                    "version": REVISION,
                    "unique_texts": len(corpus),
                    "snapshot_sha256": index.snapshot,
                    "embedding_seconds": index.embedding_seconds,
                },
            )
        finally:
            provider.close()


def comparison(rows, families, *, verified_candidate=False):
    groups = {}
    for method, split in product(METHODS, SPLITS):
        primary = [
            r
            for r in rows
            if r["method"] == method and r["split"] == split and r["budget"] == 256
        ]
        if primary:
            groups[f"{method}/{split}"] = aggregate(
                primary, metric="unique_evidence_coverage", arms=list(ARMS), seed=104098
            )
    arms = {}
    for group in ARMS:
        receipts = [f["arms"][group] for f in families]
        state = Counter(
            x.get("independent", x.get("verdict")) or "NOT_RUN" for x in receipts
        )
        selected = Counter(
            selected_article(family, group, verified_candidate)[1]
            for family in families
        )
        arms[group] = {
            "assigned": len(receipts),
            "selection_provenance": dict(selected),
            "generated": sum(bool(x.get("candidate")) for x in receipts),
            "recommended_research": sum(
                x.get("accepted_research", False) for x in receipts
            ),
            "verdicts": dict(state),
            "human_acceptance": None,
            "actual_paid_cost": None,
            "model_fact_error_rate": None,
        }
    return {
        "scope": (
            "LOCAL_SYNTHETIC_SIX_FAMILY"
            if len(families) == 6
            else "LOCAL_SYNTHETIC_FAMILY_PANEL"
        ),
        "families": len(families),
        "retrieval_rows": len(rows),
        "groups": arms,
        "paired_bm25_and_dense": groups,
        "metric_null_reason": "Missing independent human factual judgments or observed platform transactions.",
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--bm25-only", action="store_true")
    parser.add_argument("--verified-candidate", action="store_true")
    args = parser.parse_args()
    families = json.loads(
        (args.output / "article-runs-private-local.json").read_text(encoding="utf8")
    )
    for family in families:
        if set(family["arms"]) != set(ARMS):
            raise ValueError("incomplete assigned arms")
    started = perf_counter()
    dense = None
    tracemalloc.start()
    try:
        if not args.bm25_only:
            with offline_database() as db:
                for index, dense in dense_index(
                    db, families, verified_candidate=args.verified_candidate
                ):
                    rows = list(
                        retrieval(
                            families, index, verified_candidate=args.verified_candidate
                        )
                    )
        else:
            rows = list(retrieval(families, verified_candidate=args.verified_candidate))
        _, peak = tracemalloc.get_traced_memory()
    finally:
        tracemalloc.stop()
    label = "verified-candidate" if args.verified_candidate else "retained"
    with (args.output / f"{label}-retrieval-pairs.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    write(
        args.output
        / (
            "candidate-comparison-summary.json"
            if args.verified_candidate
            else "paired-comparison-summary.json"
        ),
        comparison(rows, families, verified_candidate=args.verified_candidate)
        | {
            "dense": dense,
            "python_peak_bytes": peak,
            "elapsed_seconds": round(perf_counter() - started, 3),
            "process_peak_bytes": None,
            "gpu_peak_bytes": None,
        },
    )


if __name__ == "__main__":
    main()
