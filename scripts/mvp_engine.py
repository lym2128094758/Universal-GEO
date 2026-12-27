"""Offline, resume-safe six-profile experiments on frozen article projections."""

import argparse
import random
import time
from collections import Counter
from contextlib import ExitStack
from pathlib import Path

from geo.build_lab.contracts import REVISION
from geo.build_lab.mvp_engine import PROFILES, Config, profile, prompt, proxy, retrieve
from geo.experiments.local_pilot_retrieval import LocalIndex
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding
from geo.studio import models8
from geo.studio.rd4_generation import infer
from geo.studio.rd4_interventions import arms
from scripts.geo_research_runner import digest
from scripts.rd2_audit225 import read, store
from scripts.rd3_runner import code_hash, execute, file_hash, freeze
from scripts.rd4_compete463 import rivals
from scripts.rd4_matrix421 import grade, split
from scripts.rd4_models441 import serial
from scripts.rd4_score471 import score
from scripts.run_competition139 import CachedEmbedding
from scripts.run_pipeline099 import offline_database

ARMS = ["A0", "A1", "A2", "A3", "A4", "A5", "A6"]
SEEDS = [17, 42, 137, 2026, 3407]


def presets():
    def make(k, **kw):
        return profile(k, **kw).model_dump()

    return {
        "quick": [make("GE-02", dataset="smoke")],
        "low": [make("GE-02", budget=120, competitor_count=2)],
        "smoke": [
            make(k, dataset="smoke", generator=m)
            for k in PROFILES
            for m in ("qwen3_8b", "qwen25_15b")
        ],
        "full": [make(k) for k in PROFILES],
        "paper": [
            make(
                "GE-02",
                source_order="random",
                seed=s,
                competitor_count=2,
                budget=120,
                chunker="sentence",
            )
            for s in SEEDS
        ],
        "legacy": [make("GE-04", dataset="smoke", generator="qwen3_8b")],
    }


def versions(doc, model):
    t = doc["text"]
    qs = doc["queries"][:2]
    _diag, ed = arms(t, qs)
    if model["family"] != doc["family"] or model["retained"] != t:
        raise ValueError("Detached model")
    drafts = model["drafts"]
    versions = {"A0": (t, "ORIGINAL"), "A3": (ed["E06"]["text"], ed["E06"]["status"])}
    for k, m in (("A1", "plain"), ("A2", "geo"), ("A4", "evidence")):
        v = drafts.get(m, {})
        versions[k] = (v.get("text", t), v.get("status", model["status"]))
    config = profile("GE-02")

    def values(body):
        return [proxy(q, retrieve(config, q, split(body))) for q in qs]

    original = values(t)
    candidates = []
    for k in ("planned", "repair", "evidence"):
        v = drafts.get(k, {})
        if "text" in v and v["status"] == "REVIEW_REQUIRED":
            quality = values(v["text"])
            gains = [y - x for x, y in zip(original, quality, strict=True)]
            if min(gains) >= 0:
                candidates.append((sum(gains), -len(v["patch"]["after"]), k))
    if candidates:
        k = max(candidates)[2]
        versions["A5"] = (drafts[k]["text"], "SHADOW_REVIEW_" + k)
    else:
        versions["A5"] = (t, "FALLBACK")
    joint = ed["E18"]
    versions["A6"] = (
        (joint["text"], "JOINT_" + joint["status"])
        if joint["text"] != t
        else versions["A5"]
    )
    return versions


def schedule(rows, configs, preset, selection):
    used = Counter()
    jobs = []
    for i, r in enumerate(rows):
        g = r["group"]
        used[g] += 1
        if selection and r["family"] != selection:
            continue
        for config in configs:
            c = Config.model_validate(config)
            if (
                not selection
                and preset == "full"
                and c.engine_id != "GE-02"
                and used[g] > 2
            ):
                continue
            if not selection and preset == "paper" and used[g] > 2:
                continue
            arms = (
                ARMS
                if c.engine_id == "GE-02" and preset != "paper" or preset == "smoke"
                else ["A0", "A3", "A5"]
            )
            jobs.append(
                {"index": i, "family": r["family"], "config": config, "arms": arms}
            )
    if not jobs:
        raise ValueError("No matching family")
    return jobs


def run(a):
    base = a.prior
    cfgs = read(a.config) if a.config else presets()[a.preset]
    if a.model:
        cfgs = [dict(c, generator=a.model) for c in cfgs]
    configs = [Config.model_validate(c) for c in cfgs]
    ds = configs[0].dataset
    if ds not in ("smoke", "batch") or any(c.dataset != ds for c in configs):
        raise ValueError("Mixed dataset")
    inputs = a.root / f"inputs/{ds}.json"
    rows = read(inputs)
    assigned = schedule(rows, cfgs, a.preset, a.family)
    name = (
        a.preset
        + ("-" + a.family if a.family else "")
        + ("-" + a.model if a.model else "")
    )
    dest = a.root / "engine" / name
    protocol = freeze(
        dest,
        {
            "profiles.json": cfgs,
            "schedule.json": assigned,
            "dataset.json": {
                "sha": file_hash(inputs),
                "evaluation": "MVP-E1; q0 q1, all fallbacks retained",
            },
        },
    )
    identity = {
        "protocol": protocol,
        "code": code_hash(
            [
                Path(__file__),
                Path("src/geo/build_lab/mvp_engine.py"),
                Path("scripts/rd4_score471.py"),
                Path("scripts/rd4_matrix421.py"),
                Path("src/geo/studio/mvp_drafts.py"),
            ]
        ),
    }
    pins = read(base / "protocols/RD4-P1/model_manifest.json")
    sources = base / "BUILD-431/articles-local.json"
    labels = base / "BUILD-431/labels-local.json"
    for p in (sources, labels):
        if (
            file_hash(p)
            != read(base / "protocols/RD4-P1/dataset_manifest.json")[p.name]
        ):
            raise ValueError("Source drift")
    pool = read(sources)
    if a.stage in ("prepare", "all"):
        with ExitStack() as stack:
            db = embed = None
            cache = {}

            def prepare(job):
                nonlocal db, embed
                i = job["index"]
                doc = rows[i]
                c = Config.model_validate(job["config"])
                editor = c.generator if ds == "smoke" else "qwen25_15b"
                f = a.root / f"safe/{ds}/{editor}/{i:05}.json"
                receipt = read(f)
                if digest(receipt["result"]) != receipt["digest"]:
                    raise ValueError("Draft drift")
                if (i, editor) not in cache:
                    cache[i, editor] = (
                        versions(doc, receipt["result"]),
                        rivals(doc, pool),
                    )
                choices, peers = cache[i, editor]
                peers = peers.copy()
                if c.source_order == "random":
                    random.Random(c.seed).shuffle(peers)
                competitors = {
                    f"C{j}": z[2] for j, z in enumerate(peers[: c.competitor_count])
                }
                qs = doc["queries"][:2]
                variants = {
                    k: split(choices[k][0], c.chunker) | competitors
                    for k in job["arms"]
                }
                idx = None
                with ExitStack() as unit:
                    if c.engine_id in ("GE-03", "GE-04"):
                        if db is None:
                            local = (
                                Path.home()
                                / ".cache/huggingface/hub/models--gpahal--bge-m3-onnx-int8/snapshots"
                                / REVISION
                            )
                            model = local / "model_quantized.onnx"
                            tok = local / "tokenizer.json"
                            if (
                                file_hash(model) != pins["bge"]
                                or file_hash(tok) != pins["bge_tokenizer"]
                            ):
                                raise ValueError("Wrong embedding model")
                            db = stack.enter_context(offline_database())
                            provider = LocalOnnxEmbedding(
                                model, tok, provider_version=REVISION
                            )
                            stack.callback(provider.close)
                            embed = CachedEmbedding(provider)
                        conn = unit.enter_context(db.begin())
                        idx = LocalIndex(
                            conn,
                            embed,
                            set(qs)
                            | {part for v in variants.values() for part in v.values()},
                            storage="vector",
                        )
                    result = []
                    for k, docs in variants.items():
                        for j, q in enumerate(qs):
                            snap = retrieve(c, q, docs, idx)
                            result.append(
                                {
                                    "family": doc["family"],
                                    "group": doc["group"],
                                    "editor": editor,
                                    "arm": k,
                                    "qid": j,
                                    "status": choices[k][1],
                                    "changed": choices[k][0] != doc["text"],
                                    "config": job["config"],
                                    "question": q,
                                    "prompt": prompt(q, snap),
                                    "snapshot": snap,
                                    "version": digest(choices[k][0]),
                                    "peers": [
                                        z[1] for z in peers[: c.competitor_count]
                                    ],
                                    "title": doc["title"],
                                }
                            )
                    return result

            execute(dest / "retrieval", assigned, identity, prepare)
        if a.stage == "prepare":
            return
    items = []
    calls = {}
    for i in range(len(assigned)):
        r = read(dest / f"retrieval/{i:05}.json")
        if r["digest"] != digest(r["result"]) or r["input"] != digest(assigned[i]):
            raise ValueError("Retrieval drift")
        for row in r["result"]:
            c = row["config"]
            item = {
                "model": c["generator"],
                "prompt": row["prompt"],
                "temperature": c["temperature"],
                "seed": c["seed"] if c["temperature"] else 137,
            }
            key = digest(item)
            calls[key] = item
            items.append(row | {"request": key})
    print("assignments", len(items), "unique", len(calls), flush=True)

    def study(name, client):
        scheduled = [(k, v) for k, v in calls.items() if v["model"] == name]
        if not scheduled:
            return
        begin = time.monotonic()
        count = 0
        for i, (key, row) in enumerate(scheduled):
            path = a.root / "engine" / "requests" / name / key

            def predict(x, client=client):
                nonlocal count
                if a.limit and count >= a.limit:
                    raise RuntimeError("Call budget exhausted")
                if count == 0:
                    for _ in range(90):
                        try:
                            models8._device()
                            break
                        except ValueError:
                            time.sleep(2)
                c, b = client()
                count += 1
                return infer(
                    c, "answer", x["prompt"], 165, x["seed"], x["temperature"]
                ) | {"backend": dict(b)}

            if a.limit and count >= a.limit and not (path / "00000.json").exists():
                return
            execute(
                path,
                [row],
                {
                    "model": pins[name],
                    "infer": file_hash(Path("src/geo/studio/rd4_generation.py")),
                    "limit": 165,
                },
                predict,
            )
            store(
                dest / (name + "-progress.json"),
                {
                    "finished": i + 1,
                    "total": len(scheduled),
                    "new": count,
                    "seconds": time.monotonic() - begin,
                    "eta": (time.monotonic() - begin)
                    / max(count, 1)
                    * (len(scheduled) - i - 1),
                    "memory": models8._memory(),
                },
            )

    if a.stage in ("all", "generate"):
        serial(base, a.weights, study)
        if a.limit:
            return
    refs = read(labels)
    results = []
    for row in items:
        c = row["config"]
        key = row["request"]
        receipt = read(a.root / f"engine/requests/{c['generator']}/{key}/00000.json")
        result = receipt["result"]
        if (
            receipt["digest"] != digest(result)
            or result["prompt"] != row["prompt"]
            or result["backend"]["version"] != pins[c["generator"]]
        ):
            raise ValueError("Detached response")
        ref = refs[row["family"]][row["qid"]]
        if ref["query"] != row["question"]:
            raise ValueError("Reference mismatch")
        r = row["snapshot"]
        hits = grade(
            [(k, t) for k, t in r["parts"].items() if r["roles"][k].startswith("T")],
            ref,
        )
        rated = score(result["raw"], result["finish"], r, ref)
        target_only = rated["adopted"] and not any(
            ref["fact"] in s
            for k, s in r["parts"].items()
            if not r["roles"][k].startswith("T")
        )
        results.append(
            {
                k: row[k]
                for k in (
                    "family",
                    "group",
                    "arm",
                    "qid",
                    "status",
                    "changed",
                    "editor",
                    "request",
                    "version",
                )
            }
            | c
            | {
                "hit": hits["hit"],
                "context": hits["context"],
                "joint": hits["joint"],
                "conditional": hits["conditional"],
                "title_hit": any(row["title"] in s for s in r["parts"].values()),
                "unique_in_pack": target_only,
                "used": r["used"],
            }
            | rated
        )
    store(dest / "scored-local.json", results)
    print("completed", len(results), len({r["family"] for r in results}), flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for key in ("root", "prior", "weights"):
        p.add_argument(key, type=Path)
    p.add_argument("--preset", choices=presets(), default="quick")
    p.add_argument("--config", type=Path)
    p.add_argument("--family")
    p.add_argument("--model", choices=["qwen3_8b", "qwen25_15b"])
    p.add_argument(
        "--stage", choices=["all", "prepare", "generate", "score"], default="all"
    )
    p.add_argument("--limit", type=int, default=0)
    a = p.parse_args()
    if a.limit < 0:
        raise ValueError("Invalid budget")
    run(a)
