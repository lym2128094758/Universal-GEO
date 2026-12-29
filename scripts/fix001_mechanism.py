"""FIX-10 historical development panel. No access to FIX-09 or production data."""

import sys
from collections import Counter
from pathlib import Path
from time import perf_counter

from geo.build_lab.contracts import REVISION
from geo.build_lab.mvp_engine import order, profile
from geo.document_processing.knowledge_chunking import TOKENS
from geo.experiments.local_pilot_retrieval import rank
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding
from geo.studio.rd4_interventions import arms
from geo.studio.rd4_workbench import SCOPE
from scripts.bt_infer import peers
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash, freeze
from scripts.rd4_matrix421 import split

PANEL = (
    "original",
    "seam",
    "front",
    "title",
    "repeat",
    "no_echo",
    "fixed",
    "context",
    "source",
    "equal",
    "joint",
    "subject",
    "answer_first",
    "A3",
)
BUDGETS = (120, 256, 512, 1024, 2048)
PLAN = {
    "version": "FIX10-historical-dev-v1",
    "families": "First two documents per topic in frozen V4-R1 order. No outcome-based selection.",
    "endpoints": "First and second historical hidden queries. Descriptive evidence visibility and independently scored stored responses. No generalisation claims.",
    "variants": PANEL,
    "budgets": BUDGETS,
    "retrieval": "GE-01..06 at all budgets. GE-04 lexical F1 reranked RRF, separate pure RRF. Secondary BM25 256 sentence, overlap stride, no competitor, four competitors, competitor-first, reverse.",
    "answer_panel": "Original, raw E06 and A3 historical answers, both sizes, GE-02 primary. Optional new generation on first per topic at 256, subject to separate accounting.",
    "dedup": "One title one unit, never pool environments. Controls are research-only and cannot authorize edits.",
}


def equalize(render, target, size):
    for token in ("※", "●", "□", "◇"):
        base = size(render(token))
        n = target - base + 1
        for i in (n, n - 1, n + 1, n - 2, n + 2):
            if 0 < i < 512 and size(render(token * i)) == target:
                return render(token * i)
    raise ValueError("no tokenizer-matched control")


def design(doc, chosen, title, size):
    text = doc["text"]
    query = doc["questions"][0]
    job, edits = arms(text, doc["questions"])
    slot = job["choices"][0]
    a, b = slot["span"]
    x, y = slot["block_span"]
    s = text[a:b]
    before, after = text[:a], text[b:]

    def at(t):
        return before + "\n\n" + t + "\n\n" + after

    def pair(q):
        return at("问：" + q + "\n答：" + s)

    fixed = pair(query)
    if fixed != edits["E06"]["text"] or fixed != chosen["versions"]["rawE06"]:
        raise ValueError("E06 differs from frozen")
    joint = next(
        c["text"] for c in chosen["preview"]["candidates"] if c["id"] == "joint"
    )
    block = str(text[:x].count("\n\n") + 1)
    choices = {
        "original": text,
        "seam": at(s),
        "front": s + "\n\n" + before + after,
        "title": at("问：" + query + "\n" + s),
        "repeat": at(s + "\n" + s),
        "no_echo": at("答：" + s),
        "fixed": fixed,
        "context": edits["E09"]["text"],
        "source": at("问：" + query + "\n答：" + s + "\n原文依据：第" + block + "段。"),
        "equal": equalize(pair, size(fixed), size),
        "joint": joint,
        "subject": at("主题：" + title + "\n问：" + query + "\n答：" + s),
        "answer_first": at("答：" + s + "\n问：" + query),
        "A3": chosen["versions"]["A3"],
    }
    if tuple(choices) != PANEL or not all(s in t for t in choices.values()):
        raise ValueError("control lost source")
    return {
        "variants": choices,
        "source_range": [a, b],
        "block_range": [x, y],
        "contains_scope": int(bool(SCOPE.search(text[x:y]))),
        "tokens": {k: size(t) for k, t in choices.items()},
        "budget_units": {k: len(TOKENS.findall(t)) for k, t in choices.items()},
    }


def prepare(root, out, tokenizer):
    inputs = read(root / "protocol-v2-r1.json")["inputs"]
    if (
        not all(file_hash(root / "sealed" / name) == h for name, h in inputs.items())
        or read(root / "preregistration.json")["version"] != "V4-R1"
    ):
        raise ValueError("require frozen R1 input")
    docs = read(root / "sealed/design.json")
    if len(docs) != 260:
        raise ValueError("not the historical main group")
    pins = read(root / "selection-lock.json")
    keys = read(root / "sealed/keys-local.json")
    counts = Counter()
    panel = {}
    for doc in docs:
        counts[doc["sector"]] += 1
        if counts[doc["sector"]] > 2:
            continue
        k = doc["id"]
        f = root / "chosen" / (k + ".json")
        if file_hash(f) != pins[k]:
            raise ValueError("choice drift")
        panel[k] = design(
            doc,
            read(f),
            keys[k]["title"],
            lambda t: len(tokenizer.encode(t, add_special_tokens=False).ids),
        ) | {"slot": counts[doc["sector"]]}
    if len(panel) != 12:
        raise ValueError("incomplete design")
    freeze(out, {"design-local.json": panel})
    freeze(
        out,
        {
            "design-lock.json": {
                "input": inputs,
                "choices": file_hash(root / "selection-lock.json"),
                "panel": file_hash(out / "design-local.json"),
                "script": file_hash(Path(__file__)),
            }
        },
    )
    return docs, panel


class Cosine:
    def __init__(self, matrix):
        self.matrix = matrix

    def dense(self, query, docs):
        import numpy as np

        vec = self.matrix[query]
        return {
            k: float(
                np.dot(vec, self.matrix[v])
                / (np.linalg.norm(vec) * np.linalg.norm(self.matrix[v]))
            )
            for k, v in docs.items()
        }


def dense(root, out):
    import numpy as np
    from tokenizers import Tokenizer

    freeze(out, {"plan.json": PLAN})
    folder = (
        Path.home()
        / ".cache/huggingface/hub/models--gpahal--bge-m3-onnx-int8/snapshots"
        / REVISION
    )
    model, tok = folder / "model_quantized.onnx", folder / "tokenizer.json"
    pin = read(root / "software.json")["models"]
    if file_hash(model) != pin["bge"] or file_hash(tok) != pin["bge_tokenizer"]:
        raise ValueError("BGE pin")
    tokenizer = Tokenizer.from_file(str(tok))
    tokenizer.no_truncation()
    tokenizer.no_padding()
    docs, panel = prepare(root, out, tokenizer)
    refs = read(root / "sealed/hidden-local.json")
    provider = LocalOnnxEmbedding(model, tok, provider_version=REVISION, batch_size=4)
    try:
        for doc in docs:
            k = doc["id"]
            if k not in panel:
                continue
            if (out / "STOP").exists():
                return
            path = out / "dense" / (k + ".json")
            if path.exists():
                if read(path)["design"] != file_hash(out / "design-lock.json"):
                    raise ValueError("stale receipt")
                continue
            chunks = {
                a: split(t) | peers(doc, docs) for a, t in panel[k]["variants"].items()
            }
            qlist = [r["query"] for r in refs[k]["hidden"]]
            strings = sorted(
                set(qlist) | {x for pool in chunks.values() for x in pool.values()},
                key=lambda t: (len(t), t),
            )
            lengths = [len(tokenizer.encode(t).ids) for t in strings]
            start = perf_counter()
            matrix = np.asarray(provider.embed_texts(strings), dtype=np.float32)
            sec = perf_counter() - start
            if matrix.shape != (len(strings), 1024) or not np.isfinite(matrix).all():
                raise ValueError("invalid vectors")
            index = Cosine(dict(zip(strings, matrix, strict=True)))
            result = {}
            for i, q in enumerate(qlist):
                result[str(i)] = {}
                for arm, blocks in chunks.items():
                    ranks = {
                        engine: order(
                            profile(engine, competitor_count=2), q, blocks, index
                        )[0]
                        for engine in ("GE-03", "GE-04")
                    }
                    ranks["rrf_only"] = [
                        r["key"] for r in rank(q, blocks, index)["rrf"]
                    ]
                    result[str(i)][arm] = ranks
            freeze(
                path.parent,
                {
                    path.name: {
                        "design": file_hash(out / "design-lock.json"),
                        "seconds": sec,
                        "vectors": len(strings),
                        "long": sum(x > 512 for x in lengths),
                        "ranks": result,
                    }
                },
            )
            print(k, len(strings), round(sec, 3), flush=True)
    finally:
        provider.close()
    freeze(
        out,
        {
            "dense-lock.json": {
                k: file_hash(out / "dense" / (k + ".json")) for k in panel
            }
        },
    )


if __name__ == "__main__":
    dense(*map(Path, sys.argv[1:]))
