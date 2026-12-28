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

"""Sensitivity analysis over local retrieval rankings only."""

from geo.build_lab.stages import f1
from geo.experiments.context_packing import Packing, Passage, pack
from geo.experiments.local_pilot_retrieval import rank


def simulate(docs, q, index, ref, arm, k):
    modes = [
        "equal",
        "keyword",
        "vector",
        "budget120",
        "rerank",
        "extra_peers",
        "last_source",
        "repeat_penalty",
        "trust_competitor",
    ]
    rows = []
    for extended in (False, True):
        candidates = {
            a: v for a, v in docs.items() if extended or a not in ("C2", "C3")
        }
        r = rank(q, candidates, index)

        def ordering(method, r=r):
            return {x["key"]: j + 1 for j, x in enumerate(r[method])}

        bm = ordering("bm25")
        dense = ordering("bge_m3_pgvector")
        for mode in modes:
            if extended != (mode == "extra_peers"):
                continue
            alpha = {"keyword": 0.8, "vector": 0.2}.get(mode, 0.5)
            scores = {
                a: (alpha / (60 + bm[a]) if a in bm else 0)
                + ((1 - alpha) / (60 + dense[a]) if a in dense else 0)
                for a in candidates
            }
            if mode == "repeat_penalty":
                for a, t in candidates.items():
                    if t[:16] and any(
                        b != a and t[:16] in v for b, v in candidates.items()
                    ):
                        scores[a] *= 0.7
            if mode == "trust_competitor":
                for a in candidates:
                    if a.startswith("C"):
                        scores[a] *= 1.15
            order = sorted(candidates, key=lambda a: -scores[a])
            if mode == "rerank":
                order.sort(key=lambda a: -f1(q, candidates[a]))
            if mode == "last_source":
                order.reverse()
            packed = pack(
                [
                    Passage(
                        a,
                        candidates[a],
                        role="target" if a.startswith("T") else "other",
                    )
                    for a in order
                ],
                120 if mode == "budget120" else 256,
                Packing.TOKEN_TRUNCATION,
            )
            selected = [
                (
                    v["passage_id"],
                    candidates[v["passage_id"]]
                    .encode()[: v["passage_byte_span"][1]]
                    .decode(),
                )
                for v in packed["trace"]
                if v["passage_byte_span"] and v["passage_id"].startswith("T")
            ]
            z = grade(selected, ref)
            rows.append(
                {
                    "family": k,
                    "arm": arm,
                    "environment": "SIMULATED",
                    "scenario": mode,
                    "top_target": next(
                        (j for j, a in enumerate(order, 1) if a.startswith("T")), None
                    ),
                    "hit": z["hit"],
                    "answer_visible": z["answer"],
                    "complete": z["context"],
                    "business": None,
                }
            )
    return rows


def run(root, drift=False):
    cfg = read(root / "protocol-v2-r1.json")
    lock = read(root / "choices3-lock.json")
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
    folder = root / ("drift3-checked" if drift else "panel3")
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
                ch = root / "choices3" / path.name
                if file_hash(ch) != lock[k]:
                    raise ValueError("choices3")
                bodies = read(ch)["texts"]
                group = [x for x in docs if x["sector"] == s]
                i = group.index(d)
                peers = {
                    f"C{j}": group[(i + 1 + j) % len(group)]["text"]
                    for j in range(4 if drift else 2)
                }
                variants = {
                    a: split(t) | peers
                    for a, t in bodies.items()
                    if a in ("A0", "A3", "A7", "rawA2", "V3")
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
                    if drift:
                        for a, v in variants.items():
                            results.extend(simulate(v, q, index, ref, a, k))
                    for j in [] if drift else range(1, 7):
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
    run(Path(sys.argv[1]), "drift" in sys.argv)
