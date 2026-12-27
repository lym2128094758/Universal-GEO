"""Low-memory schedule for the frozen vector cells. Score only real cache receipts."""

import argparse
from contextlib import ExitStack
from pathlib import Path

from scripts.core002_trial import (
    REVISION,
    CachedEmbedding,
    LocalIndex,
    LocalOnnxEmbedding,
    cached,
    file_hash,
    freeze,
    offline_database,
    prompt,
    protocol,
    read,
    retrieve,
    serial,
    split,
    tasks,
)


def prepare(root, prior):
    docs, pins = protocol(root, prior)
    refs = read(root / "data/labels-local.json")
    path = (
        Path.home()
        / ".cache/huggingface/hub/models--gpahal--bge-m3-onnx-int8/snapshots"
        / REVISION
    )
    model, tok = path / "model_quantized.onnx", path / "tokenizer.json"
    if file_hash(model) != pins["bge"] or file_hash(tok) != pins["bge_tokenizer"]:
        raise ValueError("pin")
    jobs = []
    with ExitStack() as stack:
        db = stack.enter_context(offline_database())
        provider = LocalOnnxEmbedding(model, tok, provider_version=REVISION)
        stack.callback(provider.close)
        embed = CachedEmbedding(provider)
        for doc in docs:
            if not doc["vector"]:
                continue
            k = doc["id"]
            group = [v for v in docs if v["sector"] == doc["sector"]]
            offset = group.index(doc)
            rivals = {
                f"C{j}": group[(offset + j + 1) % len(group)]["text"] for j in range(2)
            }
            pool = read(root / "pool" / (k + ".json"))["pool"]
            for _, _, ref, arms, c, _ in tasks(doc, refs[k], pool, True):
                q = ref["query"]
                variants = {a: split(pool[a]["text"], c.chunker) | rivals for a in arms}
                with db.begin() as conn:
                    idx = LocalIndex(
                        conn,
                        embed,
                        {q} | {s for v in variants.values() for s in v.values()},
                        storage="vector",
                    )
                    for v in variants.values():
                        jobs.append([k, prompt(q, retrieve(c, q, v, idx))])
    freeze(root / "vector-input", {"requests.json": jobs})


def prime(root, prior, weights):
    _, pins = protocol(root, prior)

    def run(name, client):
        if name == "qwen25_15b":
            for k, p in read(root / "vector-input/requests.json"):
                cached(root, client, pins[name], "answer", p, 165, k)

    serial(prior, weights, run)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("root", "prior", "weights"):
        p.add_argument(k, type=Path)
    p.add_argument("action", choices=("prepare", "prime"))
    a = p.parse_args()
    if a.action == "prepare":
        prepare(a.root, a.prior)
    else:
        prime(a.root, a.prior, a.weights)
