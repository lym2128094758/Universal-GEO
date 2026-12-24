"""Evaluate the frozen Pilot-003 and shared joint versions using the E3 local index."""

import argparse
import os
from hashlib import sha256
from pathlib import Path

from sqlalchemy import create_engine
from tokenizers import Tokenizer

from geo.experiments.local_pilot_retrieval import LocalIndex
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding
from scripts.geo_model002_r1_corpus import SPLITS, canonical
from scripts.geo_model002_r1_retrieval import evaluate
from scripts.geo_model002_r1_run import save, saved
from scripts.geo_model002_r2_corpus import checked, protocol
from scripts.geo_model002_r2_run import JOINT, LIVE
from scripts.geo_model002_rate_limit import retry_backup
from scripts.geo_model002_retrieval import chunks


def versions(out, case):
    yield "A", "delivered", case["source"]
    for folder, key in ((LIVE, case["focus"]), (JOINT, "joint")):
        path = out / folder / case["id"] / key / "result.json"
        result = saved(path) or saved(retry_backup(path))
        for arm, record in (result or {}).get("arms", {}).items():
            if arm == "A":
                continue
            label = arm if folder == LIVE else "J" + arm
            for stage, name in (("raw", "raw"), ("delivered", "retained")):
                if body := record.get(name):
                    yield label, stage, body
            if arm == "E":
                for step in record.get("rounds", []):
                    if body := step.get("outcome", {}).get("text"):
                        yield label, "round" + str(step["round"]), body


def evaluate_case(out, case, corpus, engine, embedder, offsets):
    path = out / "13_检索评价" / (case["id"] + ".json")
    bodies = list(versions(out, case))
    peers = {
        item["id"]: item["source"][:850]
        for item in corpus
        if item["industry"] == case["industry"] and item["id"] != case["id"]
    }
    digest = sha256(
        canonical([protocol(corpus), bodies, peers, embedder.provider_version])
    ).hexdigest()
    if (existing := saved(path)) and existing["signature"] == digest:
        return
    if existing and all(body == case["source"] for _, _, body in bodies):
        original_signature = sha256(
            canonical([protocol(corpus), [bodies[0]], peers, embedder.provider_version])
        ).hexdigest()
        if original_signature in {
            existing["signature"],
            existing.get("original_signature"),
        }:
            baseline = [
                row
                for row in existing["rows"]
                if row["arm"] == "A" and row["artifact"] == "delivered"
            ]
            results = [
                row | {"arm": arm, "artifact": stage}
                for arm, stage, _ in bodies
                for row in baseline
            ]
            save(
                path,
                existing
                | {
                    "signature": digest,
                    "original_signature": original_signature,
                    "rows": results,
                },
            )
            print(case["id"], len(results), "reused identical original", flush=True)
            return
    queries = [q for q in case["questions"] if q["answerability"] != "UNANSWERABLE"]
    docs = {
        s: {key: chunks(text, offsets, s) for key, text in peers.items()}
        for s in SPLITS
    }
    targets = {
        (body, s): chunks(body, offsets, s)
        for body in {v[-1] for v in bodies}
        for s in SPLITS
    }
    vocabulary = {q["query_text"] for q in queries}
    for collection in [
        *targets.values(),
        *(x for cut in docs.values() for x in cut.values()),
    ]:
        vocabulary.update(collection)
    results = []
    with engine.begin() as db:
        db.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS vector")
        index = LocalIndex(db, embedder, vocabulary, storage="vector")
        cache = {}
        for arm, stage, body in bodies:
            for split in SPLITS:
                passages = {
                    f"peer:{k}:{i}": text
                    for k, values in docs[split].items()
                    for i, text in enumerate(values)
                }
                passages.update(
                    {f"target:{i}": text for i, text in enumerate(targets[body, split])}
                )
                for q in queries:
                    key = (q["query_id"], body, split)
                    if key not in cache:
                        criteria = {
                            "query": q["query_text"],
                            "required": [s["quote"] for s in q["evidence_spans"]],
                            "alternatives": [
                                s["acceptable_paraphrases"] for s in q["evidence_spans"]
                            ],
                        }
                        cache[key] = list(evaluate(criteria, passages, index, offsets))
                    results.extend(
                        dict(
                            family=case["id"],
                            query_id=q["query_id"],
                            population=q["answerability"],
                            focus=q["query_id"] == case["focus"],
                            arm=arm,
                            artifact=stage,
                            split=split,
                            **row,
                        )
                        for row in cache[key]
                    )
    save(
        path,
        {
            "signature": digest,
            "competitor_sha256": {
                k: sha256(v.encode()).hexdigest() for k, v in peers.items()
            },
            "embedding_revision": embedder.provider_version,
            "pgvector_sha256": index.snapshot,
            "rows": results,
        },
    )
    print(case["id"], len(results), flush=True)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("model", type=Path)
    args = p.parse_args()
    token = args.model / "tokenizer.json"
    tok = Tokenizer.from_file(str(token))
    embedder = LocalOnnxEmbedding(
        args.model / "model_quantized.onnx",
        token,
        provider_version=args.model.name,
        max_length=128,
        batch_size=16,
    )
    engine = create_engine(os.environ["GEO_TEST_ADMIN_DATABASE_URL"])
    try:
        corpus = checked()
        for case in corpus:
            evaluate_case(
                args.out,
                case,
                corpus,
                engine,
                embedder,
                lambda text: tok.encode(text, add_special_tokens=False).offsets,
            )
    finally:
        embedder.close()
        engine.dispose()


if __name__ == "__main__":
    main()
