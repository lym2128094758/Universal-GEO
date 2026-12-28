"""Read-only V4 environment panel. Vectors and content stay inside the local run."""

import sys
from collections import Counter
from pathlib import Path

from geo.build_lab.contracts import REVISION
from geo.build_lab.mvp_engine import order, profile
from geo.experiments.local_pilot_retrieval import LocalIndex, rank
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding
from scripts.bt_infer import peers
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash, freeze
from scripts.rd4_matrix421 import split
from scripts.run_competition139 import CachedEmbedding
from scripts.run_pipeline099 import offline_database

ARMS = ("A0", "A3", "V4")
MODES = (
    "GE-01",
    "GE-02",
    "GE-03",
    "GE-04",
    "GE-05",
    "GE-06",
    "budget120",
    "budget512",
    "budget1024",
    "budget2048",
    "sentence",
    "stride",
    "single",
    "four",
    "reverse",
    "rrf_only",
    "limit_one",
    "no_dedup",
    "low_quality",
    "competitor_first",
    "no_rewrite",
    "top3",
    "citation_full",
)
GENERATE = (
    "GE-01",
    "GE-03",
    "GE-04",
    "GE-05",
    "GE-06",
    "budget120",
    "budget512",
    "budget1024",
    "budget2048",
    "sentence",
    "stride",
    "single",
    "four",
    "reverse",
    "rrf_only",
    "limit_one",
    "low_quality",
    "citation_full",
)
MODELS = ("qwen25_15b", "qwen3_8b")


def inputs(root):
    cfg = read(root / "protocol-v2-r1.json")
    if not all(file_hash(root / "sealed" / k) == h for k, h in cfg["inputs"].items()):
        raise ValueError("sealed inputs")
    docs = read(root / "sealed/design.json")
    pins = read(root / "selection-lock.json")
    labels = read(root / "sealed/hidden-local.json")
    counts = Counter()
    tasks = []
    for d in docs:
        counts[d["sector"]] += 1
        slot = counts[d["sector"]]
        if slot > 6:
            continue
        k = d["id"]
        f = root / "chosen" / (k + ".json")
        if file_hash(f) != pins[k]:
            raise ValueError("selection")
        ver = read(f)["versions"]
        if d["text"] != ver["A0"]:
            raise ValueError("wrong control")
        tasks.append((d, slot, labels[k]["hidden"][0], {a: ver[a] for a in ARMS}))
    if len(tasks) != 36 or len(counts) != 6:
        raise ValueError("strata")
    return docs, tasks


def manifest(root, out, tasks):
    pin = read(
        root.parents[1] / "GEO-AUTONOMOUS-RD-004/protocols/RD4-P1/model_manifest.json"
    )
    contract = {
        "arms": ARMS,
        "modes": MODES,
        "generate": GENERATE,
        "models": MODELS,
        "model_pins": pin,
        "families": [[d["id"], slot] for d, slot, _, _ in tasks],
        "generation_subset": "first per sector for all generation modes on 1.5B, GE-03/GE-04 on 8B. Main GE-02 via separate sealed run.",
        "arms_lock": file_hash(root / "selection-lock.json"),
        "sealed_lock": file_hash(root / "protocol-v2-r1.json"),
        "outcome": "strict adopted, secondary environment probes",
        "dense_script": file_hash(Path(__file__)),
        "retrieval": file_hash(Path("src/geo/build_lab/mvp_engine.py")),
    }
    freeze(out, {"grid-lock.json": contract})
    return pin


def run(root, out):
    docs, tasks = inputs(root)
    pin = manifest(root, out, tasks)
    folder = (
        Path.home()
        / ".cache/huggingface/hub/models--gpahal--bge-m3-onnx-int8/snapshots"
        / REVISION
    )
    model, tok = folder / "model_quantized.onnx", folder / "tokenizer.json"
    if file_hash(model) != pin["bge"] or file_hash(tok) != pin["bge_tokenizer"]:
        raise ValueError("BGE pin")
    provider = LocalOnnxEmbedding(model, tok, provider_version=REVISION)
    try:
        with offline_database() as db:
            embed = CachedEmbedding(provider)
            for d, _, label, versions in tasks:
                k = d["id"]
                if (out / "STOP").exists():
                    return
                f = out / "dense" / (k + ".json")
                if f.exists():
                    continue
                q = label["query"]
                blocks = {a: split(t) | peers(d, docs) for a, t in versions.items()}
                with db.begin() as c:
                    index = LocalIndex(
                        c,
                        embed,
                        {q} | {v for docs0 in blocks.values() for v in docs0.values()},
                        storage="vector",
                    )
                    result = {}
                    for a, b in blocks.items():
                        result[a] = {
                            e: order(profile(e, competitor_count=2), q, b, index)[0]
                            for e in ("GE-03", "GE-04")
                        }
                        result[a]["rrf_only"] = [
                            z["key"] for z in rank(q, b, index)["rrf"]
                        ]
                    freeze(
                        f.parent, {f.name: {"arms": result, "snapshot": index.snapshot}}
                    )
                print(k, len(embed.cache), flush=True)
    finally:
        provider.close()
    freeze(
        out,
        {
            "dense-lock.json": {
                d["id"]: file_hash(out / "dense" / (d["id"] + ".json"))
                for d, _, _, _ in tasks
            }
        },
    )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
