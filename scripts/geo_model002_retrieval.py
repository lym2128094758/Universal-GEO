"""Evaluate retained pilot versions with identical within-family competitors."""

import argparse
import json
import os
from hashlib import sha256
from pathlib import Path
from uuid import UUID

from sqlalchemy import create_engine
from tokenizers import Tokenizer

from geo.decision.plan002_state import Chunk, load_context, slices
from geo.document_processing.ir import parse_document
from geo.experiments.local_pilot_retrieval import LocalIndex, rank
from geo.experiments.pilot001 import ranking_summary
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding
from scripts.geo_model002_corpus import checked_cases, freeze

MODES = ("fixed", "overlap", "structure")
BUDGETS = (120, 256, 512, 1024, 2048)


def chunks(body, offsets, mode):
    ir = parse_document(
        body.encode(),
        "markdown",
        tenant_id=UUID(int=1),
        version_id=UUID(int=1),
        source_uri="SYNTHETIC:GEO-MODEL-002",
        parser_version="wp08-ir-3",
    )
    return [body[span.start : span.end] for span in slices(body, ir, offsets, mode)]


def retrieval_metrics(query, required, docs, index, offsets):
    gold = {
        key: sum(clause in body for clause in required)
        for key, body in docs.items()
        if key.startswith("T")
    }
    gold = {key: score for key, score in gold.items() if score}
    for method, hits in rank(query, docs, index).items():
        keys = [hit["key"] for hit in hits]
        stats = ranking_summary(keys, gold)
        cursor = 0
        positions = {}
        for key in keys:
            positions[cursor] = key
            cursor += len(docs[key]) + 2
        pool = "\n\n".join(docs[key] for key in keys)
        ordered = [Chunk(at, at + len(docs[key])) for at, key in positions.items()]
        for budget in BUDGETS:
            selected = load_context(pool, ordered, offsets, budget, "prefix")
            evidence = [
                pool[span.start : span.end]
                for span in selected
                if positions[span.start].startswith("T")
            ]
            exact = sum(
                any(clause in passage for passage in evidence) for clause in required
            )
            top5 = sum(
                any(key in gold and clause in docs[key] for key in keys[:5])
                for clause in required
            )
            yield {
                "ranker": method,
                "budget": budget,
                "article_hit_at_1": keys[0].startswith("T"),
                "chunk_hit_at_1": stats.get("hit@1", 0),
                "chunk_recall_at_3": stats.get("recall@3"),
                "chunk_recall_at_5": stats.get("recall@5"),
                "mrr": stats.get("mrr", 0),
                "ndcg_at_5": stats.get("ndcg@5", 0),
                "gold_chunk_count": len(gold),
                "gold_evidence_count": len(required),
                "unique_evidence_recall_at_5": top5 / len(required),
                "necessary_exact_fact_coverage": exact / len(required),
                "full_exact_evidence_support": exact == len(required),
                "retrieved_docs": len(keys),
                "top5": keys[:5],
            }


def competitors(cases, current):
    peers = [
        item
        for item in cases
        if item["industry"] == current["industry"]
        and item["family"] != current["family"]
    ]
    return {
        item["id"]: "\n\n".join(item["source"].split("\n\n")[:13]) for item in peers
    }


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    cli.add_argument("traces", type=Path)
    cli.add_argument("model", type=Path)
    args = cli.parse_args()
    cases = checked_cases()
    tokenizer_path = args.model / "tokenizer.json"
    tokenizer = Tokenizer.from_file(str(tokenizer_path))

    def offsets(value):
        return tokenizer.encode(value, add_special_tokens=False).offsets

    model = LocalOnnxEmbedding(
        args.model / "model_quantized.onnx",
        tokenizer_path,
        provider_version=args.model.name,
        max_length=128,
        batch_size=16,
    )
    engine = create_engine(os.environ["GEO_TEST_ADMIN_DATABASE_URL"])
    args.output.mkdir(parents=True, exist_ok=True)
    metadata = {
        "preregistration": freeze()["protocol"],
        "model_revision": args.model.name,
        "snapshot": "same two independently authored same-industry peers truncated at the same heading for every arm",
        "embedding_max_tokens": 128,
        "chunk_width": 96,
        "phase": "LOCAL_E3",
    }
    try:
        for case in cases:
            key = case["id"]
            path = args.traces / key / "result.json"
            stages = {"A": {"retained": case["source"], "status": "PASS"}}
            if path.exists():
                stage_result = json.loads(path.read_text(encoding="utf8"))
                assert (
                    stage_result["source_sha256"]
                    == sha256(case["source"].encode()).hexdigest()
                )
                stages = stage_result["arms"]
            peer_snapshot = competitors(cases, case)
            observations = []
            prepared = {}
            for mode in MODES:
                peers = {
                    f"P-{pid}-{i}": value
                    for pid, document in peer_snapshot.items()
                    for i, value in enumerate(chunks(document, offsets, mode))
                }
                for arm, row in stages.items():
                    if isinstance(retained := row.get("retained"), str):
                        targets = {
                            f"T-{i}": value
                            for i, value in enumerate(chunks(retained, offsets, mode))
                        }
                        prepared[(arm, mode)] = targets | peers
            with engine.begin() as db:
                db.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS vector")
                unique = {
                    case["query"],
                    *(p for docs in prepared.values() for p in docs.values()),
                }
                index = LocalIndex(db, model, unique, storage="vector")
                cache = {}
                for (arm, mode), docs in prepared.items():
                    signature = (mode, tuple(docs.items()))
                    if signature not in cache:
                        cache[signature] = list(
                            retrieval_metrics(
                                case["query"], case["required"], docs, index, offsets
                            )
                        )
                    observations.extend(
                        {
                            "arm": arm,
                            "split": mode,
                            "candidate_status": stages[arm]["status"],
                        }
                        | row
                        for row in cache[signature]
                    )
            record = metadata | {
                "case_id": key,
                "partition": case["partition"],
                "competitor_sha256": {
                    name: sha256(body.encode()).hexdigest()
                    for name, body in peer_snapshot.items()
                },
                "vector_snapshot_sha256": index.snapshot,
                "embedding_seconds": index.embedding_seconds,
                "rows": observations,
            }
            (args.output / f"{key}.json").write_text(
                json.dumps(record, ensure_ascii=False), encoding="utf8"
            )
            print(f"{key}: {len(observations)} rows", flush=True)
    finally:
        model.close()
        engine.dispose()


if __name__ == "__main__":
    main()
