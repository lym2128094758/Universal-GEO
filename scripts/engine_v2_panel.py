"""Secondary retrieval endpoint on the first two test families in each stratum."""

import sys
from collections import Counter
from pathlib import Path

from geo.build_lab.contracts import REVISION
from geo.build_lab.mvp_engine import profile, retrieve
from geo.experiments.local_pilot_retrieval import LocalIndex
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding
from scripts.rd2_audit225 import read, store
from scripts.rd3_runner import file_hash
from scripts.rd4_matrix421 import grade, split
from scripts.run_competition139 import CachedEmbedding
from scripts.run_pipeline099 import offline_database


def run(root):
    cfg = read(root / "protocol-v2-r1.json")
    lock = read(root / "choices-lock.json")
    docs = [
        d for d in read(root / "sealed/design.json") if cfg["split"][d["id"]] == "test"
    ]
    labels = read(root / "sealed/hidden-local.json")
    seen = Counter()
    p = (
        Path.home()
        / ".cache/huggingface/hub/models--gpahal--bge-m3-onnx-int8/snapshots"
        / REVISION
    )
    onnx, tok = p / "model_quantized.onnx", p / "tokenizer.json"
    pins = read(
        root.parents[1] / "GEO-AUTONOMOUS-RD-004/protocols/RD4-P1/model_manifest.json"
    )
    if file_hash(onnx) != pins["bge"] or file_hash(tok) != pins["bge_tokenizer"]:
        raise ValueError("embedding drift")
    provider = LocalOnnxEmbedding(onnx, tok, provider_version=REVISION)
    folder = root / "panel"
    folder.mkdir(exist_ok=True)
    try:
        with offline_database() as db:
            embed = CachedEmbedding(provider)
            for d in docs:
                s = d["sector"]
                seen[s] += 1
                k = d["id"]
                path = folder / (k + ".json")
                if seen[s] > 2 or path.exists():
                    continue
                ch = root / "choices" / path.name
                if file_hash(ch) != lock[k]:
                    raise ValueError("choices")
                bodies = read(ch)["texts"]
                group = [x for x in docs if x["sector"] == s]
                i = group.index(d)
                peers = {
                    f"C{j}": group[(i + 1 + j) % len(group)]["text"] for j in range(2)
                }
                variants = {
                    a: split(t) | peers for a, t in bodies.items() if a.startswith("A")
                }
                ref = labels[k]["hidden"][0]
                q = ref["query"]
                results = []
                with db.begin() as conn:
                    index = LocalIndex(
                        conn,
                        embed,
                        {q} | {x for v in variants.values() for x in v.values()},
                        storage="vector",
                    )
                    for j in range(1, 7):
                        name = f"GE-{j:02}"
                        for a, v in variants.items():
                            snap = retrieve(
                                profile(name, budget=256, competitor_count=2),
                                q,
                                v,
                                index if j in (3, 4) else None,
                            )
                            hit = grade(
                                [
                                    (snap["roles"][n], t)
                                    for n, t in snap["parts"].items()
                                    if snap["roles"][n].startswith("T")
                                ],
                                ref,
                            )
                            results.append(
                                {
                                    "family": k,
                                    "engine": name,
                                    "arm": a,
                                    "hit": hit["hit"],
                                    "visible": hit["answer"],
                                    "conditional": hit["conditional"],
                                }
                            )
                store(path, results)
                print(k, flush=True)
    finally:
        provider.close()


if __name__ == "__main__":
    run(Path(sys.argv[1]))
