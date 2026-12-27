"""Frozen read-only evaluation. Only this side of the seal can access gold labels."""

import argparse
from contextlib import ExitStack
from pathlib import Path

from geo.build_lab.contracts import REVISION
from geo.build_lab.mvp_engine import profile, prompt, retrieve
from geo.experiments.local_pilot_retrieval import LocalIndex
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding
from scripts.core002_generate import cached
from scripts.rd2_audit225 import fingerprint, read, store
from scripts.rd3_runner import file_hash, freeze
from scripts.rd4_matrix421 import grade, split
from scripts.rd4_models441 import serial
from scripts.rd4_score471 import score
from scripts.run_competition139 import CachedEmbedding
from scripts.run_pipeline099 import offline_database

MAIN = ("A0", "A2", "A3", "A5", "A6", "A13")
MINI = ("A0", "A3", "A13")


def protocol(root, prior):
    code = Path(__file__).resolve().parents[1]
    pins = read(prior / "protocols/RD4-P1/model_manifest.json")
    files = read(root / "pool/sealed.json")
    docs = read(root / "data/design.json")
    for doc in docs:
        name = doc["id"] + ".json"
        if files[name] != [file_hash(root / k / name) for k in ("generation", "pool")]:
            raise ValueError("Selection drift")
    plan = {
        "study": "CORE-002",
        "source": "DRCD official answer aliases; title cluster",
        "n": len(docs),
        "generator": "qwen25_15b",
        "model": pins["qwen25_15b"],
        "bge": pins["bge"],
        "evaluation": "GE-02 paragraph 256, two cyclic same-stratum rivals; paired by family. First hidden question, all families, A13 vs A0 A2 A3 A5. Exact official answer and supported target whole-sentence quote. No parameter tuning. Missing answer scores zero.",
        "secondary": "All hidden retrieval. First four per stratum: all pool arms on first hidden, second hidden when present and target on main arms; H0-9 design, reformulation, secondary, hidden, negative and solo; generate H on first per stratum. GE01-06 first per stratum on A0 A3 A13. Other cells retrieval only.",
        "oracle": "Post hoc per family, correct+adopted, ties prefer original then lower cost then id. Safe includes WP13 PASS and shadow PASS; deployment retains source.",
        "stats": "Paired family mean, 5000 percentile bootstrap and sign permutations seed 402; Holm across eight primary tests. All other analyses exploratory.",
        "selection": "design only, 0.75 exact anchor + 0.25 proxy, GE01 120 GE02 256; min delta >=0, mean - 0.02 edit share - 0.30 population sd > 1e-9. Missing anchors excluded.",
        "seed": 137,
        "temperature": 0,
        "answer_limit": 165,
        "split_seed": 62002,
        "data": {
            x: file_hash(root / x)
            for x in (
                "pool/sealed.json",
                "generation/binding.json",
                "data/design.json",
                "data/labels-local.json",
                "data/sources-local.json",
            )
        },
        "code": {},
    }
    plan["code"] = {
        k: file_hash(code / k)
        for k in (
            "scripts/core002_sources.py",
            "scripts/core002_generate.py",
            "scripts/core002_lock.py",
            "scripts/core002_pool.py",
            "scripts/core002_trial.py",
            "scripts/rd4_matrix421.py",
            "scripts/rd4_score471.py",
            "src/geo/studio/core002_patch.py",
            "src/geo/build_lab/mvp_engine.py",
            "src/geo/studio/mvp_drafts.py",
        )
    }
    freeze(root, {"15_预注册与数据冻结记录.json": plan})
    print("sealed", file_hash(root / "15_预注册与数据冻结记录.json"), flush=True)
    return docs, pins


def tasks(doc, labels, pool, vector):
    h = labels["hidden"][0]
    panel = doc["panel"]
    if vector:
        if doc["vector"]:
            for k in ("GE-03", "GE-04"):
                yield (
                    "engines",
                    "hidden0",
                    h,
                    MINI,
                    profile(k, competitor_count=2),
                    True,
                )
        return
    c = profile("GE-02", competitor_count=2)
    for i, ref in enumerate(labels["hidden"]):
        yield (
            "primary",
            f"hidden{i}",
            ref,
            tuple(pool) if panel else tuple("A" + str(j) for j in range(14)),
            c,
            False,
        )
    if not panel:
        return
    q, other = labels["design"]
    yield "transfer", "target", q, MAIN, c, True
    for kind, ref in [
        ("target", q),
        (
            "alternate",
            q
            | {
                "query": "请说明，"
                + q["query"].replace("何時", "什么时候").replace("什麼", "何種")
            },
        ),
        ("other", other),
        ("hidden0", h),
        (
            "negative",
            {"query": "该文所列样机的紫外标定编号是什么？", "answers": [], "fact": ""},
        ),
        ("solo", h),
    ]:
        yield (
            "ablation",
            kind,
            ref,
            tuple(f"H{i}" for i in range(10)),
            profile("GE-02", competitor_count=0) if kind == "solo" else c,
            doc["vector"],
        )
    for budget in (120, 256, 512, 1024, 2048):
        for mode in ("sentence", "paragraph", "fixed"):
            yield (
                "budget",
                "hidden0",
                h,
                MINI,
                profile("GE-02", budget=budget, chunker=mode, competitor_count=2),
                False,
            )
    for key in ("GE-01", "GE-02", "GE-05", "GE-06"):
        yield (
            "engines",
            "hidden0",
            h,
            MINI,
            profile(key, competitor_count=2),
            doc["vector"],
        )
        yield (
            "shuffle",
            "hidden0",
            h,
            MINI,
            profile(key, competitor_count=2, source_order="random", seed=42),
            False,
        )


def evaluate(root, prior, weights, phase):
    docs, pins = protocol(root, prior)
    if phase == "seal":
        return
    refs = read(root / "data/labels-local.json")
    vector = phase == "vector"
    with ExitStack() as stack:
        if vector:
            local = (
                Path.home()
                / ".cache/huggingface/hub/models--gpahal--bge-m3-onnx-int8/snapshots"
                / REVISION
            )
            model, tok = local / "model_quantized.onnx", local / "tokenizer.json"
            if (
                file_hash(model) != pins["bge"]
                or file_hash(tok) != pins["bge_tokenizer"]
            ):
                raise ValueError("BGE drift")
            db = stack.enter_context(offline_database())
            provider = LocalOnnxEmbedding(model, tok, provider_version=REVISION)
            stack.callback(provider.close)
            embed = CachedEmbedding(provider)

        def run(name, client):
            if name != "qwen25_15b":
                return
            for doc in docs:
                k = doc["id"]
                dest = root / phase / (k + ".json")
                if dest.exists() or vector and not doc["vector"]:
                    continue
                pool_file = read(root / "pool" / (k + ".json"))
                pool = pool_file["pool"]
                texts = {a: v["text"] for a, v in pool.items()} | {
                    f"H{i}": v for i, v in enumerate(pool_file["ablation"])
                }
                group = [v for v in docs if v["sector"] == doc["sector"]]
                offset = group.index(doc)
                rivals = {
                    f"C{j}": group[(offset + j + 1) % len(group)]["text"]
                    for j in range(2)
                }
                rows = []
                for batch, role, ref, arms, c, generate in tasks(
                    doc, refs[k], pool, vector
                ):
                    q = ref["query"]
                    variants = {
                        a: split(texts[a], c.chunker)
                        | (rivals if c.competitor_count else {})
                        for a in arms
                    }
                    with ExitStack() as unit:
                        idx = None
                        if vector:
                            idx = LocalIndex(
                                unit.enter_context(db.begin()),
                                embed,
                                {q}
                                | {s for v in variants.values() for s in v.values()},
                                storage="vector",
                            )
                        snaps = {}
                        for arm, v in variants.items():
                            sha = fingerprint(texts[arm])
                            if sha not in snaps:
                                snaps[sha] = retrieve(c, q, v, idx)
                            snap = snaps[sha]
                            if role == "negative":
                                snap = snap | {"condition": "negative"}
                            gold = grade(
                                [
                                    (snap["roles"][i], s)
                                    for i, s in snap["parts"].items()
                                    if snap["roles"][i].startswith("T")
                                ],
                                ref,
                            )
                            z = {
                                "family": k,
                                "sector": doc["sector"],
                                "batch": batch,
                                "role": role,
                                "arm": arm,
                                "engine": c.engine_id,
                                "budget": c.budget,
                                "chunker": c.chunker,
                                "used": snap["used"],
                                "length": len(texts[arm]),
                                "change": len(texts[arm]) - len(doc["text"]),
                                "sha": sha,
                                "sources": snap["roles"],
                                "ranked": snap["ranked"],
                                "query": fingerprint(q),
                                **gold,
                            }
                            if generate or (
                                batch == "primary"
                                and (
                                    (role == "hidden0" and (panel_or_main(doc, arm)))
                                    or (doc["panel"] and arm in MAIN)
                                )
                            ):
                                g = cached(
                                    root,
                                    client,
                                    pins[name],
                                    "answer",
                                    prompt(q, snap),
                                    165,
                                    k,
                                )
                                z.update(
                                    request=g["key"],
                                    prompt=g["prompt_hash"],
                                    cached=g["hit"],
                                    result=score(g["raw"], g["finish"], snap, ref),
                                )
                            rows.append(z)
                store(dest, rows)
                print(
                    phase,
                    k,
                    len(rows),
                    sum(z.get("cached") is False for z in rows),
                    flush=True,
                )

        serial(prior, weights, run)


def panel_or_main(doc, arm):
    return doc["panel"] or arm in MAIN


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("root", "prior", "weights"):
        p.add_argument(k, type=Path)
    p.add_argument("phase", choices=("seal", "trial", "vector"))
    a = p.parse_args()
    evaluate(a.root, a.prior, a.weights, a.phase)
