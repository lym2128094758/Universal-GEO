"""Pre-registered family study. No access to hidden references until choices are locked."""

import argparse
from contextlib import ExitStack
from pathlib import Path

from geo.build_lab.contracts import REVISION
from geo.build_lab.mvp_engine import prompt, retrieve
from geo.build_strategy import fingerprint
from geo.experiments.local_pilot_retrieval import LocalIndex
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding
from geo.studio.engine_shadow import features, load, predict
from scripts.core002_generate import cached
from scripts.core002_trial import tasks
from scripts.rd2_audit225 import read, store
from scripts.rd3_runner import file_hash, freeze
from scripts.rd4_matrix421 import grade, split
from scripts.rd4_models441 import serial
from scripts.rd4_score471 import score
from scripts.run_competition139 import CachedEmbedding
from scripts.run_pipeline099 import offline_database

BASE = ("A0", "A1", "A2", "A3", "A4", "A5", "A6", "A13")
SMALL = ("A0", "A3", "A13")


def controls(doc, obj, model):
    pool = obj["pool"]
    rule = obj["choices"]["rule"]
    pred = []
    for arm in ("A3", "A6"):
        row = pool[arm]
        if not row["ranked"] or not row["executable"] or min(row["delta"]) < 0:
            continue
        try:
            gain, rank = predict(
                model, features(doc["text"], doc["questions"], row["text"], arm)
            )
        except ValueError:
            continue
        value = gain - model["mae"] - 0.02 * row["cost"]
        if rank > 0 and value > 0:
            pred.append((value, -row["cost"], arm))
    return {
        "rule": rule,
        "model": max(pred)[2] if pred else "A0",
        "random": obj["choices"]["random"],
        "new": obj["choices"]["conservative"],
    }


def pre(root, prior, modeldir):
    audit = read(root / "pretrain-isolation.json")
    if any(file_hash(root / "sealed" / k) != h for k, h in audit["hashes"].items()):
        raise ValueError("holdout drift")
    g = root / "experiment"
    docs = read(g / "data/design.json")
    if [x | {"panel": False, "vector": False} for x in docs] != read(
        root / "sealed/design.json"
    ):
        raise ValueError("source drift")
    weights = read(modeldir / "training.json")["model"]
    model = load(modeldir / "model.json", weights)
    pins = read(prior / "protocols/RD4-P1/model_manifest.json")
    code = Path(__file__).resolve().parents[1]
    spec = {
        "id": "ENGINE-E3",
        "hypothesis": "A13 vs A0, A3 with same safety gates",
        "sample": len(docs),
        "source": "DRCD development, prior title and 5-gram exclusions, all remaining qualified clusters, no user material",
        "precision": "95 families: worst-case binary proportion half-width about 10 pp. Paired uncertainty from observed discordance.",
        "eligibility": "WP13 PASS, shadow PASS, changed, executable; otherwise original. A13 frozen conservative. No body mixing. Model ablation advisory only.",
        "primary": "First natural hidden alias correct and strict adoption. Parse failures zero. One article per family. GE-02 paragraph 256 two cyclic same stratum competitors.",
        "other": "Second natural hidden when available. First 18 panel ex-post raw/safe joint oracle and design transfer; first 6 six engines. A14 rule and M05 same pool. GE01 fixed and GE02 BM25 alternate Qwen3 on first two only. Synthetic negatives and title controls exploratory.",
        "strata": "hard = design target sentence absent from first 256 characters or length > 1000; others ordinary",
        "statistics": "Paired family percentile bootstrap and sign permutation 5000 draws seed 402. Holm 4 tests. One version per family. Oracle ties prefer A0 then cheapest. No early efficacy stop. Zero new paid calls.",
        "seed": 137,
        "temperature": 0,
        "limit": 165,
        "model": weights,
        "models": {
            k: pins[k] for k in ("qwen25_15b", "qwen3_8b", "bge", "bge_tokenizer")
        },
        "inputs": audit["hashes"],
        "design": file_hash(g / "data/design.json"),
        "code": {
            k: file_hash(code / k)
            for k in (
                "scripts/engine_trial.py",
                "scripts/engine_evaluate.py",
                "scripts/core002_generate.py",
                "scripts/core002_trial.py",
                "scripts/core002_pool.py",
                "scripts/rd4_score471.py",
                "scripts/rd4_matrix421.py",
                "src/geo/studio/engine_shadow.py",
                "src/geo/studio/mvp_drafts.py",
                "src/geo/studio/core002_patch.py",
            )
        },
    }
    freeze(root, {"preregistered.json": spec})
    return docs, pins, model


def seal(root, docs, model):
    g = root / "experiment"
    sealed = read(g / "pool/sealed.json")
    choices = {}
    for d in docs:
        k = d["id"]
        filename = k + ".json"
        if sealed[filename] != [
            file_hash(g / p / filename) for p in ("generation", "pool")
        ]:
            raise ValueError("pool drift")
        obj = read(g / "pool" / filename)
        opts = controls(d, obj, model)
        u = read(g / "generation" / filename)["diagnosis"]["choices"]
        opts["difficulty"] = (
            "hard"
            if len(d["text"]) > 1000 or not u or u[0]["text"] not in d["text"][:256]
            else "ordinary"
        )
        choices[k] = opts
    freeze(
        root,
        {
            "decisions.json": choices,
            "locked.json": {
                "protocol": file_hash(root / "preregistered.json"),
                "pool": file_hash(g / "pool/sealed.json"),
            },
        },
    )
    return choices


def prepare(root, docs, pins, model, vector):
    selection = seal(root, docs, model)
    g = root / "experiment"
    labels = read(root / "sealed/hidden-local.json")
    folder = g / ("dense" if vector else "lexical")
    folder.mkdir(exist_ok=True)
    with ExitStack() as stack:
        if vector:
            p = (
                Path.home()
                / ".cache/huggingface/hub/models--gpahal--bge-m3-onnx-int8/snapshots"
                / REVISION
            )
            onnx, tok = p / "model_quantized.onnx", p / "tokenizer.json"
            if (
                file_hash(onnx) != pins["bge"]
                or file_hash(tok) != pins["bge_tokenizer"]
            ):
                raise ValueError("BGE drift")
            db = stack.enter_context(offline_database())
            provider = LocalOnnxEmbedding(onnx, tok, provider_version=REVISION)
            stack.callback(provider.close)
            embed = CachedEmbedding(provider)
        for i, d in enumerate(docs):
            k = d["id"]
            f = folder / (k + ".json")
            if f.exists() or vector and not d["vector"]:
                continue
            obj = read(g / "pool" / f.name)
            pool = obj["pool"]
            bodies = {a: x["text"] for a, x in pool.items()} | {
                f"H{j}": x for j, x in enumerate(obj["ablation"])
            }
            group = [x for x in docs if x["sector"] == d["sector"]]
            offset = group.index(d)
            peers = {
                f"C{j}": group[(offset + 1 + j) % len(group)]["text"] for j in range(2)
            }
            jobs = []
            for batch, role, ref, arms, c, _ in tasks(d, labels[k], pool, vector):
                arms = list(arms)
                primary = batch == "primary"
                if primary:
                    arms = (
                        list(pool)
                        if d["panel"] and role == "hidden0"
                        else list(
                            dict.fromkeys(
                                [
                                    *BASE,
                                    selection[k]["rule"],
                                    selection[k]["model"],
                                    selection[k]["random"],
                                ]
                            )
                        )
                    )
                if batch == "transfer":
                    arms = list(BASE)
                if batch == "ablation" and role not in (
                    "hidden0",
                    "negative",
                    "target",
                    "alternate",
                    "other",
                    "solo",
                ):
                    continue
                q = ref["query"]
                variants = {
                    a: split(bodies[a], c.chunker)
                    | (peers if c.competitor_count else {})
                    for a in arms
                }
                with ExitStack() as unit:
                    idx = None
                    if vector:
                        idx = LocalIndex(
                            unit.enter_context(db.begin()),
                            embed,
                            {q} | {x for v in variants.values() for x in v.values()},
                            storage="vector",
                        )
                    memo = {}
                    for a, v in variants.items():
                        h = fingerprint(bodies[a])
                        if h not in memo:
                            memo[h] = retrieve(c, q, v, idx)
                        snap = memo[h]
                        if role == "negative":
                            snap = snap | {"condition": "negative"}
                        grade1 = grade(
                            [
                                (snap["roles"][j], s)
                                for j, s in snap["parts"].items()
                                if snap["roles"][j].startswith("T")
                            ],
                            ref,
                        )
                        actual = (
                            primary
                            or batch == "transfer"
                            or (
                                d["vector"]
                                and batch in ("engines", "shuffle", "ablation")
                            )
                        )
                        second = (
                            i < 2
                            and batch == "engines"
                            and c.engine_id in ("GE-01", "GE-02")
                        )
                        jobs.append(
                            {
                                "batch": batch,
                                "role": role,
                                "arm": a,
                                "engine": c.engine_id,
                                "chunker": c.chunker,
                                "budget": c.budget,
                                "used": snap["used"],
                                "family": k,
                                "sector": d["sector"],
                                "version": h,
                                "actual": actual,
                                "second": second,
                                "hit": grade1["hit"],
                                "conditional": grade1["conditional"],
                                "answer_visible": grade1["answer"],
                                "length": len(bodies[a]),
                                "ref": ref if actual else None,
                                "snap": snap if actual else None,
                            }
                        )
            store(f, jobs)
            print("prepared", k, len(jobs), flush=True)


def answer(root, prior, weights, pins, name):
    g = root / "experiment"
    out = g / name
    out.mkdir(exist_ok=True)

    def run(m, client):
        if m != name:
            return
        for f in sorted((g / "lexical").glob("U*.json")):
            if m == "qwen3_8b" and f.stem not in ("U001", "U002"):
                continue
            dest = out / f.name
            dense = g / "dense" / f.name
            if dest.exists():
                continue
            jobs = read(f) + (read(dense) if dense.exists() else [])
            rows = []
            for j in jobs:
                ref = j.pop("ref")
                snap = j.pop("snap")
                if m == "qwen3_8b" and not j["second"]:
                    continue
                if j["actual"]:
                    query = prompt(ref["query"], snap)
                    receipt = cached(
                        g, client, pins[m], "answer", query, 165, j["family"]
                    )
                    z = score(receipt["raw"], receipt["finish"], snap, ref)
                    j.update(
                        request=receipt["key"],
                        cached=receipt["hit"],
                        prompt=receipt["prompt_hash"],
                        sources=snap["roles"],
                        **{
                            k: z[k]
                            for k in (
                                "correct",
                                "adopted",
                                "fact",
                                "exact",
                                "supported",
                                "parsed",
                                "abstain",
                                "scope",
                                "claim_unverified",
                            )
                        },
                    )
                rows.append(j)
            store(dest, rows)
            print(name, f.stem, len(rows), flush=True)

    serial(prior, weights, run)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("root", "prior", "modeldir", "weights"):
        p.add_argument(k, type=Path)
    p.add_argument(
        "step", choices=("pre", "prepare", "dense", "qwen25_15b", "qwen3_8b")
    )
    a = p.parse_args()
    docs, pins, model = pre(a.root, a.prior, a.modeldir)
    if a.step in ("prepare", "dense"):
        prepare(a.root, docs, pins, model, a.step == "dense")
    elif a.step != "pre":
        seal(a.root, docs, model)
        if (
            len(list((a.root / "experiment/lexical").glob("U*.json"))) != len(docs)
            or len(list((a.root / "experiment/dense").glob("U*.json"))) != 6
        ):
            raise ValueError("unprepared")
        answer(a.root, a.prior, a.weights, pins, a.step)
