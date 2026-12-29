"""BT003-11. Visible-only historical packet study using the existing six engines."""

import argparse
from dataclasses import asdict
from pathlib import Path

import numpy as np

from geo.build_lab.mvp_engine import profile, proxy, retrieve
from geo.build_strategy import fingerprint
from geo.studio import models8
from geo.studio.engine_v3_lab import locations
from scripts.bt2_environment import configuration, model_provider, pack_ranked, rank_for
from scripts.engine_v2_width import write
from scripts.fix001_mechanism import Cosine
from scripts.rd2_audit225 import read
from scripts.rd3_runner import digest, file_hash, freeze
from scripts.v4_environments import chunks, target

PLAN = {
    "selection": "F001..F048 in order, first four with a rankable new substantive edit, first such edit in pool order. No outcome filters.",
    "rivals": "Other visible documents, same sector then other sectors, increasing family ID; self and duplicate bodies excluded.",
    "anchors": "Visible-question anchor from original via locations, unchanged for both arms. A lexical diagnostic, no answer gold.",
    "families": 4,
    "roles": [0, 1],
    "answers": "First two families, visible Q0, both arms, 256 tokens, GE-02 standard + full citation, GE-04 standard for 1.5B; GE-02 standard for 8B.",
    "extra": "RRF without reranker is an ablation, not a seventh engine. No held-out data or production action.",
}
BASE = "GE-02:256:paragraph:ranked:2"
HYBRID = "GE-04:256:paragraph:ranked:2"


def rivals(doc, docs, count):
    result = {}
    if count == 0:
        return result
    ordered = sorted(docs, key=lambda d: (d["sector"] != doc["sector"], d["id"]))
    seen = {doc["text"]}
    for other in ordered:
        if other["id"] == doc["id"] or other["text"] in seen:
            continue
        result[f"C{len(result)}"] = other["text"]
        seen.add(other["text"])
        if len(result) == count:
            return result
    raise ValueError("not enough distinct competitors")


def pick(doc, body):
    if (
        body["id"] != doc["id"]
        or body["original"] != doc["text"]
        or body["questions"] != doc["questions"]
    ):
        raise ValueError("visible source or question mismatch")
    for row in body["candidates"]:
        if not (
            row["operation"].startswith("bt3-")
            and row["rankable"]
            and row["substantive"]
        ):
            continue
        if not (
            row["text"] != doc["text"]
            and row["eligible"]
            and row["qualification"]["level"] == 3
            and row["qualification"]["recommend"]
            and row["gate"] == "PASS"
            and row["wp13"] is True
            and row["proof"]["state"] == "AUTO_PASS"
        ):
            raise ValueError("rankable row failed its own contract")
        return row
    return None


def register(out, design):
    docs = read(design)
    if [d["id"] for d in docs] != [f"F{i:03}" for i in range(1, 49)] or any(
        len(d["questions"]) != 2 for d in docs
    ):
        raise ValueError("wrong development panel")
    freeze(
        out,
        {
            "plan.json": PLAN
            | {
                "design": file_hash(design),
                "grid": {
                    k: [e, asdict(s), post]
                    for k, (e, s, post) in configuration().items()
                },
            }
        },
    )
    return docs


def panel(docs, pool):
    selected = []
    for d in docs:
        row = pick(d, read(pool / (d["id"] + ".json")))
        if row:
            selected.append((d, row))
        if len(selected) == PLAN["families"]:
            break
    if len(selected) != PLAN["families"]:
        raise ValueError("insufficient eligible families")
    return selected


def matrix(doc, versions, tables, provider):
    texts = set(doc["questions"])
    for arm in versions:
        texts.update(tables[arm, "paragraph", 2].values())
    strings = sorted(texts, key=lambda s: (len(s), s))
    vectors = np.asarray(provider.embed_texts(strings), dtype=np.float32)
    if (
        vectors.shape != (len(strings), 1024)
        or not np.isfinite(vectors).all()
        or np.any(np.linalg.norm(vectors, axis=1) == 0)
    ):
        raise ValueError("dense artifact result")
    return Cosine(dict(zip(strings, vectors, strict=True))), len(strings)


def analyze(doc, docs, row, provider):
    settings = configuration()
    versions = {"original": doc["text"], "new": row["text"]}
    tables = {}
    for arm, body in versions.items():
        for _, s, _ in settings.values():
            key = arm, s.chunker, s.competitors
            if key not in tables:
                tables[key] = chunks(body, s) | rivals(doc, docs, s.competitors)
    index, n = matrix(doc, versions, tables, provider)
    anchors = locations(doc["text"], doc["questions"])
    rows = []
    jobs = []
    for i, q in enumerate(doc["questions"]):
        anchor = next(
            (doc["text"][a:b] for a, b, question in anchors if question == q), None
        )
        for arm in versions:
            ranks = {}
            for name, (engine, s, post) in settings.items():
                docs_for_rank = tables[arm, s.chunker, s.competitors]
                key = engine, s.chunker, s.competitors
                if key not in ranks:
                    ranks[key] = rank_for(engine, q, docs_for_rank, index)
                snap = pack_ranked(ranks[key], docs_for_rank, s, post)
                if name in (BASE, HYBRID):
                    control = retrieve(
                        profile(
                            engine, budget=s.budget, competitor_count=s.competitors
                        ),
                        q,
                        docs_for_rank,
                        index,
                    )
                    if any(control[k] != snap[k] for k in ("roles", "parts", "used")):
                        raise ValueError("packet mismatch")
                    if i == 0:
                        jobs.append(
                            {
                                "family": doc["id"],
                                "role": i,
                                "arm": arm,
                                "engine": engine,
                                "query": q,
                                "snapshot": snap,
                            }
                        )
                positions = [
                    int(k) for k, code in snap["roles"].items() if code.startswith("T")
                ]
                rows.append(
                    {
                        "family": doc["id"],
                        "role": i,
                        "arm": arm,
                        "engine": engine,
                        "setting": name,
                        "budget": s.budget,
                        "target_in_context": int(bool(positions)),
                        "first_target": min(positions, default=None),
                        "full_anchor": int(any(anchor in t for _, t in target(snap)))
                        if anchor
                        else None,
                        "lexical": round(proxy(q, snap), 8),
                        "used": snap["used"],
                        "truncated": snap["truncated"],
                    }
                )
    return {"rows": rows, "jobs": jobs, "embeddings": n}


def run(root, pool, out):
    docs = register(out, next(root.glob("10_*")) / "dev48.json")
    selected = panel(docs, pool)
    manifest = [
        {"family": d["id"], "candidate": r["id"], "body": fingerprint(r["text"])}
        for d, r in selected
    ]
    cache = out / "families"
    provider, pins = model_provider(next((root.parent / "GEO-ENGINE-V4").glob("22_*")))
    lock = freeze(
        out,
        {
            "run.json": {
                "plan": file_hash(out / "plan.json"),
                "model": pins,
                "code": file_hash(Path(__file__)),
                "selected": manifest,
            }
        },
    )
    grid = []
    jobs = []
    costs = []
    loaded = False
    try:
        for i, (doc, row) in enumerate(selected):
            p = cache / (doc["id"] + ".json")
            if not p.exists():
                if not loaded and (models8._memory()["available_mib"] or 0) < 1450:
                    raise RuntimeError("insufficient free memory for dense retrieval")
                result = analyze(doc, docs, row, provider)
                loaded = True
                freeze(
                    cache,
                    {
                        p.name: {
                            "result": result,
                            "run": lock,
                            "checksum": digest(result),
                        }
                    },
                )
            checkpoint = read(p)
            result = checkpoint["result"]
            if checkpoint["run"] != lock or checkpoint["checksum"] != digest(result):
                raise ValueError("stale family checkpoint")
            grid.extend(result["rows"])
            if i < 2:
                jobs.extend(result["jobs"])
            costs.append(
                {
                    "family": doc["id"],
                    "embeddings": result["embeddings"],
                    "positions": len(result["rows"]),
                }
            )
            print(costs[-1], flush=True)
    finally:
        provider.close()
    write(out / "env-grid.csv", grid)
    write(out / "env-costs.csv", costs)
    freeze(out, {"jobs-local.json": jobs})


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root", type=Path)
    ap.add_argument("--pool", type=Path)
    ap.add_argument("--run", default="v1")
    args = ap.parse_args()
    out = next(args.root.glob("15_*")) / args.run
    if args.pool:
        run(args.root, args.pool, out)
    else:
        register(out, next(args.root.glob("10_*")) / "dev48.json")
