"""Paired competition snapshots. Reuse verified BGE embeddings, never reuse rankings across edits."""

import argparse
import random
from contextlib import ExitStack
from pathlib import Path

from geo.build_lab.contracts import REVISION
from geo.experiments.local_pilot_retrieval import LocalIndex
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding
from scripts.rd2_audit225 import read, store
from scripts.rd2_evaluate271 import BUDGETS, rank, shown
from scripts.rd3_runner import code_hash, execute, file_hash
from scripts.rd4_matrix421 import grade, split
from scripts.run_competition139 import CachedEmbedding, terms
from scripts.run_pipeline099 import offline_database


def rivals(doc, docs):
    query = terms(" ".join(doc["queries"][:2]))
    pool = [
        x for x in docs if x["group"] == doc["group"] and x["family"] != doc["family"]
    ]
    best = []
    for x in pool:
        opts = split(x["text"]).values()
        part = max(opts, key=lambda s: len(query & terms(s)))
        best.append((len(query & terms(part)), x["family"], part))
    return sorted(best, reverse=True)[:18]


def competing(t, peers):
    return split(t) | {f"C{i:02}": r[2] for i, r in enumerate(peers)}


def measure(docs, order, budget, ref):
    packed, used = shown(docs, order, budget)
    v = grade([(k, t) for k, t in packed if k.startswith("T")], ref)
    return {
        **v,
        "used": used,
        "visible_source": any(k.startswith("T") for k, _ in packed),
        "target_rank": next(
            (i for i, k in enumerate(order, 1) if k.startswith("T")), None
        ),
    }


def run(root):
    proto = root / "protocols/RD4-P1"
    out = root / "BUILD-463"
    out.mkdir(exist_ok=True)
    inputs = root / "BUILD-431/articles-local.json"
    answers = root / "BUILD-431/labels-local.json"
    manifest = read(proto / "dataset_manifest.json")
    for p in (inputs, answers):
        if file_hash(p) != manifest[p.name]:
            raise ValueError("Wrong inputs")
    local = (
        Path.home()
        / ".cache/huggingface/hub/models--gpahal--bge-m3-onnx-int8/snapshots"
        / REVISION
    )
    model = local / "model_quantized.onnx"
    tok = local / "tokenizer.json"
    files = read(proto / "model_manifest.json")
    if file_hash(model) != files["bge"] or file_hash(tok) != files["bge_tokenizer"]:
        raise ValueError("Wrong BGE")
    seeds = read(proto / "seed_manifest.json")["seeds"]
    panel = read(proto / "split_manifest.json")["panel"]
    docs = read(inputs)
    refs = read(answers)
    paths = [
        root / f"BUILD-421/drafts/{i:05}.json"
        for i, x in enumerate(docs)
        if x["family"] in panel
    ]
    assigned = []
    for p in paths:
        x = docs[int(p.stem)]
        assigned.append(
            {"family": x["family"], "seq": int(p.stem), "peers": rivals(x, docs)}
        )
    store(out / "rivals-local.json", assigned)
    identity = {
        "code": code_hash(
            [
                Path(__file__),
                Path("scripts/rd4_matrix421.py"),
                Path("scripts/rd3_runner.py"),
                Path("src/geo/experiments/local_pilot_retrieval.py"),
            ]
        ),
        "drafts": code_hash(paths),
        "protocol": code_hash(sorted(proto.glob("*"))),
    }
    with ExitStack() as stack:
        db = provider = embed = None

        def work(j):
            nonlocal db, provider, embed
            if db is None:
                db = stack.enter_context(offline_database())
                provider = LocalOnnxEmbedding(model, tok, provider_version=REVISION)
                stack.callback(provider.close)
                embed = CachedEmbedding(provider)
            doc = docs[j["seq"]]
            k = j["family"]
            choices = read(root / f"BUILD-421/drafts/{j['seq']:05}.json")["result"]
            if choices["family"] != k:
                raise ValueError("Detached edits")
            variants = {
                a: choices["edits"][a]["text"]
                for a in ["E00", "E06", "E09", "E16", "E18"]
            }
            pool = j["peers"]
            rows = []
            contexts = []
            random_rows = []
            qset = doc["queries"][:2]
            alltexts = (
                {s for t in variants.values() for s in split(t).values()}
                | {r[2] for r in pool}
                | set(qset)
            )
            with db.begin() as conn:
                index = LocalIndex(conn, embed, alltexts, storage="vector")
                for qid, q in enumerate(qset):
                    ref = refs[k][qid]
                    for arm, t in variants.items():
                        for size in (3, 5, 10):
                            texts = competing(t, pool[: size - 1])
                            rankings = rank(q, texts, index)
                            rrf = rankings["rrf"]
                            rankings["lexical_rerank"] = (
                                sorted(
                                    rrf[:12],
                                    key=lambda row: (
                                        -len(terms(q) & terms(texts[row["key"]])),
                                        row["rank"],
                                    ),
                                )
                                + rrf[12:]
                            )
                            for method, ranking in rankings.items():
                                order = [r["key"] for r in ranking]
                                for b in BUDGETS:
                                    cell = measure(texts, order, b, ref)
                                    rows.append(
                                        {
                                            "qid": qid,
                                            "arm": arm,
                                            "size": size,
                                            "retriever": method,
                                            "budget": b,
                                            **cell,
                                        }
                                    )
                                if size == 5 and method in ("bm25", "rrf"):
                                    packed, used = shown(texts, order, 256)
                                    contexts.append(
                                        {
                                            "qid": qid,
                                            "arm": arm,
                                            "method": method,
                                            "ranked": order,
                                            "pack": packed,
                                            "used": used,
                                        }
                                    )
                        for seed in seeds:
                            rng = random.Random(seed)
                            selected = rng.sample(pool, 4)
                            corpus = competing(t, selected)
                            scores = rank(q, corpus, None)["bm25"]
                            rng.shuffle(scores)
                            order = [
                                r["key"]
                                for r in sorted(scores, key=lambda v: -v["score"])
                            ]
                            random_rows.append(
                                {
                                    "qid": qid,
                                    "arm": arm,
                                    "seed": seed,
                                    "peer_ids": [x[1] for x in selected],
                                    "order": order,
                                    **measure(corpus, order, 256, ref),
                                }
                            )
            print(k, len(rows), len(embed.cache), flush=True)
            return {
                "family": k,
                "rows": rows,
                "contexts": contexts,
                "random": random_rows,
                "embedding_count": len(embed.cache),
                "snapshot": index.snapshot,
            }

        rows = execute(out / "dense", assigned, identity, work)
    store(
        out / "dense-summary.json",
        {
            "families": len(rows),
            "cells": sum(len(x["rows"]) for x in rows),
            "perturbations": sum(len(x["random"]) for x in rows),
        },
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    run(p.parse_args().root)
