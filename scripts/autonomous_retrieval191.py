"""Evaluate BM25 and BGE-M3/RRF in a temporary pgvector database."""

import argparse
import json
from collections import Counter
from pathlib import Path

from geo.build_lab.contracts import REVISION
from geo.experiments.local_pilot_retrieval import LocalIndex, rank
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding
from scripts.autonomous_cross_corpus190 import BUDGETS
from scripts.evaluate_real119 import shown
from scripts.geo_research_runner import store
from scripts.run_competition139 import CachedEmbedding, chunks, terms
from scripts.run_pipeline099 import offline_database


def candidate_corpus(text, peers):
    return {
        f"{source}/{chunk}": value
        for source, body in enumerate([text, *peers])
        for chunk, value in enumerate(chunks(body, maximum=450))
    }


def scenario(db, embedding, cases):
    rows = []
    for case in cases:
        docs = candidate_corpus(case["original"], case["peers"][:5])
        query = case["query"]
        desired = terms(query)
        with db.begin() as conn:
            index = LocalIndex(
                conn, embedding, set(docs.values()) | {query}, storage="vector"
            )
            all_rankings = rank(query, docs, index)
            rrf = all_rankings["rrf"]
            first = sorted(
                rrf[:12],
                key=lambda row: (-len(desired & terms(docs[row["key"]])), row["rank"]),
            )
            all_rankings["rrf_lexical_rerank"] = first + rrf[12:]
        for name, results in all_rankings.items():
            rank_ids = [a["key"] for a in results]
            top_target = next(
                (i for i, key in enumerate(rank_ids, 1) if key.startswith("0/")), None
            )
            for budget in BUDGETS:
                packed, used = shown(docs, rank_ids[: max(8, budget // 100)], budget)
                rows.append(
                    {
                        "family": case["family"],
                        "sector": case["sector"],
                        "method": name,
                        "budget": budget,
                        "used": used,
                        "source_has_visible_span": any(
                            k.startswith("0/") for k, _ in packed
                        ),
                        "confirmed_literal_span_visible": any(
                            k.startswith("0/") and case["answer_literal"] in slice_
                            for k, slice_ in packed
                        ),
                        "first_target_chunk_position": top_target,
                        "retrieval_trace": rank_ids,
                        "packed": packed,
                        "local_index_snapshot": index.snapshot,
                    }
                )
    return rows


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("input", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--aggregate", type=Path)
    args = p.parse_args()
    local = (
        Path.home()
        / ".cache/huggingface/hub/models--gpahal--bge-m3-onnx-int8/snapshots"
        / REVISION
    )
    provider = LocalOnnxEmbedding(
        local / "model_quantized.onnx",
        local / "tokenizer.json",
        provider_version=REVISION,
    )
    model = CachedEmbedding(provider)
    cases = json.loads(args.input.read_text(encoding="utf8"))
    try:
        with offline_database() as db:
            rows = scenario(db, model, cases)
    finally:
        provider.close()
    counts = Counter((r["method"], r["budget"]) for r in rows)
    summary = {
        "families": len(cases),
        "prepared_rivals_per_case": 5,
        "embedding_cache_texts": len(model.cache),
        "evaluations": len(rows),
        "methods": sorted({r["method"] for r in rows}),
        "context_channels": {
            f"{m}/{b}": {
                "families": n,
                "visible": sum(
                    r["source_has_visible_span"]
                    for r in rows
                    if (r["method"], r["budget"]) == (m, b)
                ),
                "literal_anchor": sum(
                    r["confirmed_literal_span_visible"]
                    for r in rows
                    if (r["method"], r["budget"]) == (m, b)
                ),
            }
            for (m, b), n in sorted(counts.items())
        },
        "dedicated_model_reranker": None,
        "semantic_nli_for_answer": None,
    }
    args.out.mkdir(parents=True, exist_ok=True)
    store(args.out / "retrieval-private-local.json", rows)
    store(args.out / "aggregate.json", summary)
    if args.aggregate:
        store(args.aggregate, summary)
    print(json.dumps({k: v for k, v in summary.items() if k != "context_channels"}))


if __name__ == "__main__":
    main()
