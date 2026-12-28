"""Trace retrieval and generation separately, keeping reference-only probes out of choices."""

import sys
from collections import Counter
from pathlib import Path

from geo.build_lab.contracts import REVISION
from geo.build_lab.mvp_engine import profile, retrieve
from geo.experiments.local_pilot_retrieval import LocalIndex, rank
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding
from geo.studio.rd3_evidence import pairs
from scripts.bt_infer import local, peers, search
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read, store
from scripts.rd3_runner import file_hash
from scripts.rd4_matrix421 import grade, split
from scripts.run_competition139 import CachedEmbedding
from scripts.run_pipeline099 import offline_database


def build(root, out):
    pin = read(
        root.parents[1] / "GEO-AUTONOMOUS-RD-004/protocols/RD4-P1/model_manifest.json"
    )
    p = (
        Path.home()
        / ".cache/huggingface/hub/models--gpahal--bge-m3-onnx-int8/snapshots"
        / REVISION
    )
    model, tok = p / "model_quantized.onnx", p / "tokenizer.json"
    assert file_hash(model) == pin["bge"] and file_hash(tok) == pin["bge_tokenizer"]
    provider = LocalOnnxEmbedding(model, tok, provider_version=REVISION)
    docs = read(root / "sealed/design.json")
    refs = read(root / "sealed/hidden-local.json")
    todo = []
    seen = Counter()
    try:
        with offline_database() as db:
            embed = CachedEmbedding(provider)
            for d in docs:
                k = d["id"]
                s = d["sector"]
                seen[s] += 1
                if seen[s] > 2:
                    continue
                ref = refs[k]["hidden"][0]
                q = ref["query"]
                other = peers(d, docs)
                vs = read(root / "choices3" / (k + ".json"))["texts"]
                blocks = {a: split(vs[a]) | other for a in ("A0", "A3")}
                first = search(vs["A0"], other, ref)["ranked"]
                fixed_order = list(
                    dict.fromkeys(["T" if x.startswith("T") else x for x in first])
                )
                with db.begin() as c:
                    index = LocalIndex(
                        c,
                        embed,
                        {q} | {v for docs0 in blocks.values() for v in docs0.values()},
                        storage="vector",
                    )
                    for a, b in blocks.items():
                        t = vs[a]
                        rankings = rank(q, b, index)

                        def best(h, b=b, rankings=rankings, ref=ref):
                            return next(
                                (
                                    z
                                    for z in rankings[h]
                                    if z["key"].startswith("T")
                                    and ref["fact"] in b[z["key"]]
                                ),
                                {},
                            )

                        r = best("bm25")
                        meta = {
                            "family": k,
                            "arm": a,
                            "length": len(t),
                            "chunks": len(b) - 2,
                            "density": sum(t.count(w) for w in pairs(q)) / len(t),
                            "bm25": r.get("score"),
                            "bm_rank": r.get("rank"),
                            "similarity": best("bge_m3_pgvector").get("score"),
                            "rrf": best("rrf").get("rank"),
                            "retrieved": int(bool(r) and r["rank"] <= 3),
                        }
                        fusion = retrieve(
                            profile("GE-04", competitor_count=2), q, b, index
                        )
                        frozen = {j: t if j == "T" else other[j] for j in fixed_order}
                        fact = ref["fact"]
                        for mode, snap in {
                            "fixed": search(t, other, ref, engine="GE-01"),
                            "replace": retrieve(profile("GE-01"), q, frozen),
                            "content": retrieve(
                                profile("GE-01"),
                                q,
                                {"T": fact if a == "A0" else "答：" + fact} | other,
                            ),
                            "requery": search(t, other, ref),
                            "fusion": fusion,
                            "short": search(t, other, ref, 120),
                            "extra": search(t, peers(d, docs, 4), ref),
                            "negative": retrieve(
                                profile("GE-01"), "虚构编号ZXQ731的登记期限是什么？", b
                            )
                            | {"condition": "negative"},
                        }.items():
                            label = (
                                ref
                                if mode != "negative"
                                else {
                                    "query": "虚构编号ZXQ731的登记期限是什么？",
                                    "answers": [],
                                    "fact": "",
                                    "context": "",
                                }
                            )
                            parts = [
                                (snap["roles"][j], v)
                                for j, v in snap["parts"].items()
                                if snap["roles"][j].startswith("T")
                            ]
                            pos = next(
                                (
                                    int(j)
                                    for j, v in snap["parts"].items()
                                    if snap["roles"][j].startswith("T") and fact in v
                                ),
                                None,
                            )
                            m = grade(parts, label)
                            todo.append(
                                [
                                    meta
                                    | {
                                        "mode": mode,
                                        "position": pos,
                                        "unique": int(
                                            sum(fact in v for _, v in parts) == 1
                                        ),
                                        "joint": m["joint"],
                                        "reranked": int(
                                            any(
                                                i.startswith("T") and fact in b[i]
                                                for i in fusion["ranked"][:3]
                                            )
                                        ),
                                    },
                                    snap,
                                    label,
                                ]
                            )
                print(k, flush=True)
    finally:
        provider.close()
    store(out / "snapshots-local.json", todo)


def generate(root, out):
    def run(ask):
        rows = []
        for meta, snap, label in read(out / "snapshots-local.json"):
            z = ask(meta["family"], snap, label)
            z.pop("request")
            rows.append(
                meta
                | z
                | {
                    "correct_without_source": int(
                        z["correct"] and not z["named"] and meta["mode"] != "negative"
                    ),
                    "wrong_source": int(z["exact"] and not z["target"]),
                }
            )
        write(out / "layers.csv", rows)
        print(len(rows))

    local(root.parents[1], out, run)


if __name__ == "__main__":
    (build if sys.argv[3] == "build" else generate)(*map(Path, sys.argv[1:3]))
