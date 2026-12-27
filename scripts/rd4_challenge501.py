"""Post-primary mechanism falsification. Keep assignments even if no edit is available."""

import argparse
import itertools
import random
import re
from contextlib import ExitStack
from pathlib import Path
from statistics import median

import numpy as np

from geo.build_lab.contracts import REVISION
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding
from scripts.rd2_audit225 import read, store
from scripts.rd2_evaluate271 import BUDGETS, rank, shown
from scripts.rd3_runner import code_hash, execute, file_hash, freeze
from scripts.rd4_matrix421 import family_stats, grade, metrics, observe
from scripts.run_competition139 import CachedEmbedding


def mask(q, seed=None):
    pos = [i for i, x in enumerate(q) if x.isalnum()]
    tokens = [q[i] for i in pos]
    if seed is None:
        tokens = ["甲" if x != "甲" else "乙" for x in tokens]
    else:
        random.Random(seed).shuffle(tokens)
    data = list(q)
    for i, v in zip(pos, tokens, strict=True):
        data[i] = v
    return "".join(data)


def variant(t, v, q, replacement):
    if v["text"] == t:
        return t
    p = v["patch"]
    tag = "\n\n问：" + q + "\n答："
    assert p["after"] == tag + p["before"] + "\n\n"
    assert t[: p["start"]] + p["after"] + t[p["end"] :] == v["text"]
    changed = (
        t[: p["start"]]
        + "\n\n问："
        + replacement
        + "\n答："
        + p["before"]
        + "\n\n"
        + t[p["end"] :]
    )
    assert len(changed) == len(v["text"])
    return changed


def semantic(t, embed):
    sentences = [v for v in re.split(r"(?<=[。！？])|\n+", t) if v.strip()]
    vectors = []
    for i in range(0, len(sentences), 8):
        vectors.extend(embed.embed_texts(sentences[i : i + 8]))
    scores = [float(np.dot(x, y)) for x, y in itertools.pairwise(vectors)]
    threshold = median(scores) if scores else -1
    parts = []
    for i, s in enumerate(sentences):
        if i and scores[i - 1] >= threshold and len(parts[-1]) + len(s) <= 450:
            parts[-1] += s
        else:
            parts.append(s)
    return {f"T{i:04}": p for i, p in enumerate(parts)}, scores


def run(root):
    out = root / "BUILD-501"
    p = root / "protocols/RD4-P1"
    protocol = freeze(
        root / "protocols/RD4-P3",
        {
            "design.json": {
                "stage": "exploratory after P1 and P2",
                "main": "all original families including fallback, E06 minus same-length neutral, and minus 5 shuffled question controls with original character inventory",
                "panel": "same panel, original and E06, semantic neighbors by median cosine, 450 char merge cap, 5 budgets, BM25 q1 and q2",
                "endpoint": "source-specific sentence hit; no pooling of seeds as families",
            }
        },
    )
    corpus = root / "BUILD-431/articles-local.json"
    labels = root / "BUILD-431/labels-local.json"
    for f in (corpus, labels):
        if file_hash(f) != read(p / "dataset_manifest.json")[f.name]:
            raise ValueError("Source mismatch")
    docs = read(corpus)
    refs = read(labels)
    seeds = read(p / "seed_manifest.json")["seeds"]
    panel = read(p / "split_manifest.json")["panel"]
    paths = sorted((root / "BUILD-421/drafts").glob("0????.json"))
    sign = {
        "code": code_hash([Path(__file__), Path("scripts/rd4_matrix421.py")]),
        "data": code_hash([*paths, corpus, labels]),
        "protocol": protocol,
    }

    def work(i):
        d = docs[i]
        k = d["family"]
        item = read(paths[i])["result"]
        assert item["family"] == k
        t = d["text"]
        v = item["edits"]["E06"]
        q = d["queries"][0]
        base = observe(t, refs[k])["cells"]
        real = observe(v["text"], refs[k])["cells"]
        y = family_stats(base, real, refs[k])
        assert (
            y
            == read(root / f"BUILD-421/matrix/{i:05}.json")["result"]["results"]["E06"][
                "metrics"
            ]
        )
        contrasts = []
        for seed in (None, *seeds):
            changed = variant(t, v, q, mask(q, seed))
            now = observe(changed, refs[k])["cells"]
            z = family_stats(base, now, refs[k])
            contrasts.append(
                {
                    "seed": seed,
                    "target": y["target"] - z["target"],
                    "other": y["other"] - z["other"],
                    "queries": [
                        [a["hit"], b["hit"], a["used"], b["used"]]
                        for a, b in zip(real, now, strict=True)
                    ],
                }
            )
        return {
            "family": k,
            "group": d["group"],
            "edited": t != v["text"],
            "contrasts": contrasts,
        }

    rows = execute(out / "matched", list(range(len(docs))), sign, work)
    summary = {}
    for g in sorted({r["group"] for r in rows}):
        tickets = [r for r in rows if r["group"] == g]
        summary[g] = {}
        for key in ("target", "other"):
            for m in ("neutral", "shuffle"):
                vector = [
                    r["contrasts"][0][key]
                    if m == "neutral"
                    else sum(v[key] for v in r["contrasts"][1:]) / len(seeds)
                    for r in tickets
                ]
                summary[g][key + "_" + m] = metrics(vector)
    store(out / "aggregate.json", summary)
    local = (
        Path.home()
        / ".cache/huggingface/hub/models--gpahal--bge-m3-onnx-int8/snapshots"
        / REVISION
    )
    model = local / "model_quantized.onnx"
    tokenizer = local / "tokenizer.json"
    pins = read(p / "model_manifest.json")
    if file_hash(model) != pins["bge"] or file_hash(tokenizer) != pins["bge_tokenizer"]:
        raise ValueError("BGE mismatch")
    with ExitStack() as stack:
        embed = None

        def second(i):
            nonlocal embed
            if embed is None:
                provider = LocalOnnxEmbedding(
                    model, tokenizer, provider_version=REVISION
                )
                stack.callback(provider.close)
                embed = CachedEmbedding(provider)
            d = docs[i]
            k = d["family"]
            edits = read(paths[i])["result"]["edits"]
            records = []
            for a in ("E00", "E06"):
                pieces, scores = semantic(edits[a]["text"], embed)
                for j, q in enumerate(d["queries"][:2]):
                    order = [r["key"] for r in rank(q, pieces, None)["bm25"]]
                    for b in BUDGETS:
                        pack, used = shown(pieces, order, b)
                        records.append(
                            {
                                "arm": a,
                                "qid": j,
                                "budget": b,
                                "chunks": len(pieces),
                                "used": used,
                                "order": order,
                                "adjacent_cosine": scores,
                                **grade(pack, refs[k][j]),
                            }
                        )
            return {"family": k, "rows": records}

        execute(
            out / "semantic",
            [i for i, d in enumerate(docs) if d["family"] in panel],
            sign | {"bge": pins["bge"]},
            second,
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    run(p.parse_args().root)
