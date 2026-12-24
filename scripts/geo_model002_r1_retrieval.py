"""Paired local Pilot-002 retrieval with frozen evidence and competitor snapshots."""

import argparse
import os
from hashlib import sha256
from pathlib import Path

from sqlalchemy import create_engine
from tokenizers import Tokenizer

from geo.decision.plan002_state import Chunk, load_context
from geo.experiments.local_pilot_retrieval import LocalIndex, rank
from geo.experiments.pilot001 import ranking_summary
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding
from geo.verification.evidence_alignment import classify
from scripts.geo_model002_r1_corpus import BUDGETS, SPLITS, checked_cases
from scripts.geo_model002_r1_run import RESULTS, save, saved
from scripts.geo_model002_rate_limit import retry_backup
from scripts.geo_model002_retrieval import chunks

SUPPORTS = {"EXACT", "RULE_EQUIVALENT"}


def evaluate(query, docs, index, offsets):
    reference = query["required"]
    alternatives = query.get("alternatives", [[] for _ in reference])

    def grade(fact, aliases, passage):
        verdict = classify(fact, passage)
        if verdict == "UNRESOLVED" and any(
            classify(alias, passage) in SUPPORTS for alias in aliases
        ):
            return "RULE_EQUIVALENT"
        return verdict

    labels = {
        key: tuple(
            grade(fact, aliases, body)
            for fact, aliases in zip(reference, alternatives, strict=True)
        )
        for key, body in docs.items()
        if key.startswith("target:")
    }
    gold = {
        key: count
        for key, items in labels.items()
        if (count := sum(x in SUPPORTS for x in items))
    }
    for method, scores in rank(query["query"], docs, index).items():
        ordered = [row["key"] for row in scores]
        summary = ranking_summary(ordered, gold)
        top5 = sum(
            any(
                labels.get(key, ("UNRESOLVED",) * len(reference))[i] in SUPPORTS
                for key in ordered[:5]
            )
            for i in range(len(reference))
        )
        cursor = 0
        spans = []
        owner = {}
        for key in ordered:
            size = len(docs[key])
            spans.append(Chunk(cursor, cursor + size))
            owner[cursor] = key
            cursor += size + 2
        pool = "\n\n".join(docs[key] for key in ordered)
        for budget in BUDGETS:
            passages = [
                pool[row.start : row.end]
                for row in load_context(pool, spans, offsets, budget, "prefix")
                if owner[row.start].startswith("target:")
            ]
            matches = [
                {grade(fact, aliases, body) for body in passages}
                for fact, aliases in zip(reference, alternatives, strict=True)
            ]
            covered = sum(bool(accepted & SUPPORTS) for accepted in matches)
            yield {
                "ranker": method,
                "budget": budget,
                "article_hit_at_1": ordered[0].startswith("target:"),
                "chunk_hit_at_1": summary.get("hit@1", 0),
                "recall_at_3": summary.get("recall@3"),
                "recall_at_5": summary.get("recall@5"),
                "mrr": summary.get("mrr", 0),
                "ndcg_at_5": summary.get("ndcg@5", 0),
                "gold_sentence_count": len(reference),
                "gold_chunk_count": len(gold),
                "unique_evidence_recall_at_5": top5 / len(reference),
                "necessary_fact_coverage": covered / len(reference),
                "full_rule_supported": covered == len(reference),
                "full_lexical_match": all("EXACT" in accepted for accepted in matches),
                "unresolved_count": sum(
                    not accepted & SUPPORTS and "CONFLICT" not in accepted
                    for accepted in matches
                ),
                "conflict_count": sum("CONFLICT" in accepted for accepted in matches),
                "grade": "INDEPENDENT_CONSERVATIVE_RULES",
                "top5": ordered[:5],
            }


def artifacts(case, delivery):
    for query in case["questions"]:
        source = case["source"]
        yield query, "A", "delivered", "PASS", source
        path = delivery / RESULTS / case["id"] / query["id"] / "result.json"
        result = saved(path) or saved(retry_backup(path))
        for arm, outcome in (result or {}).get("arms", {}).items():
            if arm == "A":
                continue
            for version, key in (("raw", "raw"), ("delivered", "retained")):
                if isinstance(body := outcome.get(key), str):
                    yield query, arm, version, outcome["status"], body


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("delivery", type=Path)
    parser.add_argument("model", type=Path)
    args = parser.parse_args()
    corpus = checked_cases()
    tok_path = args.model / "tokenizer.json"
    tokenizer = Tokenizer.from_file(str(tok_path))

    def offsets(body):
        return tokenizer.encode(body, add_special_tokens=False).offsets

    engine = create_engine(os.environ["GEO_TEST_ADMIN_DATABASE_URL"])
    embedder = LocalOnnxEmbedding(
        args.model / "model_quantized.onnx",
        tok_path,
        provider_version=args.model.name,
        max_length=128,
        batch_size=16,
    )
    destination = args.delivery / "12_检索与证据覆盖"
    destination.mkdir(exist_ok=True)
    try:
        for case in corpus:
            versions = list(artifacts(case, args.delivery))
            version_hashes = {
                f"{query['id']}:{arm}:{stage}": sha256(body.encode()).hexdigest()
                for query, arm, stage, _, body in versions
            }
            path = destination / f"{case['id']}.json"
            if (existing := saved(path)) and existing[
                "version_hashes"
            ] == version_hashes:
                continue
            peers = {
                item["id"]: item["source"][:850]
                for item in corpus
                if item["industry"] == case["industry"] and item["id"] != case["id"]
            }
            by_cut = {
                split: {
                    f"peer:{key}:{i}": passage
                    for key, body in peers.items()
                    for i, passage in enumerate(chunks(body, offsets, split))
                }
                for split in SPLITS
            }
            target_cache = {
                (body, split): {
                    f"target:{i}": passage
                    for i, passage in enumerate(chunks(body, offsets, split))
                }
                for body in {value[-1] for value in versions}
                for split in SPLITS
            }
            vocabulary = {query["query"] for query in case["questions"]}
            for collection in (*by_cut.values(), *target_cache.values()):
                vocabulary.update(collection.values())
            output = []
            with engine.begin() as db:
                db.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS vector")
                index = LocalIndex(db, embedder, vocabulary, storage="vector")
                evaluation_cache = {}
                for query, arm, stage, status, body in versions:
                    for split in SPLITS:
                        key = query["id"], body, split
                        if key not in evaluation_cache:
                            docs = target_cache[(body, split)] | by_cut[split]
                            evaluation_cache[key] = list(
                                evaluate(query, docs, index, offsets)
                            )
                        output.extend(
                            {
                                "query_id": query["id"],
                                "arm": arm,
                                "artifact": stage,
                                "safety": status,
                                "split": split,
                                **metrics,
                            }
                            for metrics in evaluation_cache[key]
                        )
            save(
                path,
                {
                    "case_id": case["id"],
                    "partition": case["partition"],
                    "version_hashes": version_hashes,
                    "embedding_revision": embedder.provider_version,
                    "embedding_seconds": index.embedding_seconds,
                    "pgvector_sha256": index.snapshot,
                    "competitor_sha256": {
                        k: sha256(v.encode()).hexdigest() for k, v in peers.items()
                    },
                    "rows": output,
                },
            )
            print(case["id"], len(output), flush=True)
    finally:
        embedder.close()
        engine.dispose()


if __name__ == "__main__":
    main()
