"""Isolated V4 drift grid, bound to the article choices before retrieval."""

import json
import os
import sys
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from pathlib import Path
from statistics import mean

from geo.build_lab.mvp_engine import order, profile, prompt, retrieve
from geo.build_lab.stages import f1
from geo.experiments.context_packing import Packing, Passage, pack
from scripts.bt_infer import peers
from scripts.core002_generate import cached
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import fingerprint, read
from scripts.rd3_runner import file_hash, freeze
from scripts.rd4_matrix421 import grade, split
from scripts.rd4_models441 import serial
from scripts.rd4_score471 import score
from scripts.v4_dense_panel import GENERATE, MODELS, MODES, inputs, manifest


@dataclass(frozen=True)
class Setting:
    engine: str = "GE-02"
    chunker: str = "paragraph"
    width: int = 450
    overlap: int = 0
    top: int = 10000
    rerank: int = 12
    rewrite: bool = True
    order: str = "ranked"
    budget: int = 256
    competitors: int = 2
    source_limit: int = 10000
    unique: bool = True
    penalty: float = 0
    citation: str = "verbatim"

    def __post_init__(self):
        if (
            self.engine not in MODES[:6]
            or self.chunker not in ("paragraph", "sentence", "stride")
            or not 0 <= self.overlap < self.width
            or self.top < 1
            or self.rerank < 0
            or not 1 <= self.budget <= 2048
            or not 0 <= self.competitors <= 8
            or self.source_limit < 1
            or self.order not in ("ranked", "reverse", "competitor_first")
            or self.penalty < 0
            or self.citation not in ("verbatim", "full")
        ):
            raise ValueError("environment settings")


def grid():
    rows = {e: Setting(engine=e) for e in MODES[:6]}
    rows.update({f"budget{b}": Setting(budget=b) for b in (120, 512, 1024, 2048)})
    rows.update(
        sentence=Setting(chunker="sentence"),
        stride=Setting(chunker="stride", width=220, overlap=48),
        single=Setting(competitors=0),
        four=Setting(competitors=4),
        reverse=Setting(engine="GE-01", order="reverse"),
        rrf_only=Setting(engine="GE-04", rerank=0),
        limit_one=Setting(source_limit=1),
        no_dedup=Setting(unique=False),
        low_quality=Setting(penalty=3),
        competitor_first=Setting(order="competitor_first"),
        no_rewrite=Setting(engine="GE-05", rewrite=False),
        top3=Setting(top=3),
        citation_full=Setting(citation="full"),
    )
    if tuple(rows) != MODES:
        raise ValueError("grid drift")
    return rows


def chunks(body, s):
    if s.chunker != "stride":
        return split(body, s.chunker)
    out = {}
    for n, i in enumerate(range(0, len(body), s.width - s.overlap)):
        value = body[i : i + s.width]
        if value.strip():
            out[f"T{n:04}"] = value
        if i + s.width >= len(body):
            break
    return out


def quality_loss(body):
    triples = [body[i : i + 3] for i in range(len(body) - 2)]
    return 1 - len(set(triples)) / max(1, len(triples))


def context(s, q, docs, dense):
    if s.engine in ("GE-03", "GE-04"):
        ranked = dense[s.engine]
        if s.engine == "GE-04":
            keys = dense["rrf_only"]
            ranked = (
                sorted(keys[: s.rerank], key=lambda k: -f1(q, docs[k]))
                + keys[s.rerank :]
            )
            if s.rerank == 12 and ranked != dense["GE-04"]:
                raise ValueError("reranking drift")
    else:
        engine = "GE-02" if s.engine == "GE-05" and not s.rewrite else s.engine
        ranked = order(profile(engine, competitor_count=s.competitors), q, docs)[0]
    if len(set(ranked)) != len(ranked) or not set(ranked) <= set(docs):
        raise ValueError("stale ranking")
    ranked = ranked[: s.top]
    if s.penalty:
        ranked = [
            k
            for i, k in sorted(
                enumerate(ranked),
                key=lambda z: z[0] + s.penalty * quality_loss(docs[z[1]]),
            )
        ]
    if s.order == "reverse":
        ranked = list(reversed(ranked))
    if s.order == "competitor_first":
        ranked = sorted(ranked, key=lambda k: k.startswith("T"))
    count = Counter()
    seen = set()
    passages = []
    for k in ranked:
        doc = docs[k]
        source = "T" if k.startswith("T") else k
        if count[source] >= s.source_limit or (s.unique and doc in seen):
            continue
        count[source] += 1
        seen.add(doc)
        passages.append(Passage(k, doc))
    raw = pack(passages, s.budget, Packing.TOKEN_TRUNCATION)
    parts = {}
    roles = {}
    for row in raw["trace"]:
        span = row["passage_byte_span"]
        if not span:
            continue
        key = str(len(parts) + 1)
        k = row["passage_id"]
        parts[key] = docs[k].encode()[: span[1]].decode()
        roles[key] = k
    return {"parts": parts, "roles": roles, "used": raw["used"], "condition": "ranked"}


def instruction(ref, snap, s):
    text = prompt(ref["query"], snap)
    if s.citation == "full":
        text = "引用必须包含完整句并保留所有原有限定条件。\n" + text
    return text


def target(snap):
    return [
        (snap["roles"][k], v)
        for k, v in snap["parts"].items()
        if snap["roles"][k].startswith("T")
    ]


def aggregate(rows, keys, values):
    groups = defaultdict(list)
    for r in rows:
        groups[tuple(r[k] for k in keys)].append(r)
    return [
        {
            **dict(zip(keys, k, strict=True)),
            "n": len(g),
            **{
                x: mean(r[x] for r in g if r[x] is not None)
                if any(r[x] is not None for r in g)
                else None
                for x in values
            },
        }
        for k, g in groups.items()
    ]


def panel(root, out):
    docs, tasks = inputs(root)
    manifest(root, out, tasks)
    locked = read(out / "dense-lock.json")
    settings = grid()
    freeze(
        out,
        {
            "settings.json": {k: asdict(v) for k, v in settings.items()},
            "evaluation-lock.json": {
                "dense": file_hash(out / "dense-lock.json"),
                "script": file_hash(Path(__file__)),
                "grade": file_hash(Path("scripts/rd4_matrix421.py")),
                "answer": file_hash(Path("scripts/rd4_score471.py")),
            },
        },
    )
    rows = []
    jobs = []
    for d, slot, label, versions in tasks:
        k = d["id"]
        q = label["query"]
        f = out / "dense" / (k + ".json")
        if file_hash(f) != locked[k]:
            raise ValueError("dense snapshot")
        dense = read(f)["arms"]
        for arm, body in versions.items():
            for name, s in settings.items():
                pool = chunks(body, s) | peers(d, docs, s.competitors)
                snap = context(s, q, pool, dense[arm])
                if name in ("GE-01", "GE-02", "GE-05", "GE-06"):
                    baseline = retrieve(profile(name, competitor_count=2), q, pool)
                    if any(snap[key] != baseline[key] for key in snap):
                        raise ValueError("pack drift")
                # Join labels only after retrieval. Context has no gold-dependent positioning.
                outcome = grade(target(snap), label)
                pos = next(
                    (
                        int(i)
                        for i, v in snap["parts"].items()
                        if snap["roles"][i].startswith("T")
                        and grade([("T", v)], label)["hit"]
                    ),
                    None,
                )
                meta = {"family": k, "arm": arm, "mode": name}
                rows.append(
                    meta
                    | {
                        "hit": outcome["hit"],
                        "joint": outcome["joint"],
                        "position": pos,
                        "used": snap["used"],
                        "sources": len(
                            {
                                "T" if x.startswith("T") else x
                                for x in snap["roles"].values()
                            }
                        ),
                        "target_blocks": len(target(snap)),
                    }
                )
                if slot == 1 and name in GENERATE:
                    jobs.append([meta, snap, label])
    if len(rows) != 36 * 3 * len(MODES) or len(jobs) != 6 * 3 * len(GENERATE):
        raise ValueError("grid size")
    freeze(out, {"jobs-local.json": jobs})
    freeze(
        out,
        {
            "jobs-lock.json": {
                "data": file_hash(out / "jobs-local.json"),
                "settings": file_hash(out / "settings.json"),
                "grid": file_hash(out / "grid-lock.json"),
            }
        },
    )
    write(out / "v4-environments.csv", rows)
    write(
        out / "v4-environment-means.csv",
        aggregate(
            rows, ("mode", "arm"), ("hit", "joint", "used", "sources", "target_blocks")
        ),
    )
    print(len(rows), len(jobs), flush=True)


def responses(root, out, model, *, verify_only=False):
    if model not in MODELS:
        raise ValueError("model")
    _, tasks = inputs(root)
    pins = manifest(root, out, tasks)
    identity = read(out / "jobs-lock.json")
    checks = read(out / "evaluation-lock.json")
    if (
        identity
        != {
            "data": file_hash(out / "jobs-local.json"),
            "settings": file_hash(out / "settings.json"),
            "grid": file_hash(out / "grid-lock.json"),
        }
        or checks["script"] != file_hash(Path(__file__))
        or checks["answer"] != file_hash(Path("scripts/rd4_score471.py"))
    ):
        raise ValueError("stale jobs")
    jobs = read(out / "jobs-local.json")
    if model == "qwen3_8b":
        jobs = [j for j in jobs if j[0]["mode"] in ("GE-03", "GE-04")]

    def execute(name, client):
        if name != model:
            return
        rows = []
        seen = {}
        for meta, snap, ref in jobs:
            if (out / "STOP").exists():
                return
            msg = instruction(ref, snap, grid()[meta["mode"]])
            key = fingerprint(
                json.dumps([pins[name], "answer", msg, 165, 137, 0], ensure_ascii=False)
            )
            src = root / "cache" / (key + ".json")
            dest = out / "cache" / src.name
            if not dest.exists() and src.is_file():
                r = read(src)
                if (
                    r["key"] != key
                    or r["prompt"] != msg
                    or r["model_version"] != pins[name]
                ):
                    raise ValueError("unbound primary receipt")
                freeze(
                    dest.parent,
                    {dest.name: r | {"environment_origin": "sealed_primary"}},
                )
            if verify_only and not dest.exists():
                raise ValueError("missing receipt")
            r = cached(out, client, pins[name], "answer", msg, 165, meta["family"])
            if r["prompt"] != msg or (
                r["limit"],
                r["seed"],
                r["temperature"],
                r["constrained"],
            ) != (165, 137, 0.0, True):
                raise ValueError("receipt protocol")
            val = score(r["raw"], r["finish"], snap, ref)
            duplicate = key in seen
            seen.setdefault(key, len(seen) + 1)
            rows.append(
                meta
                | {
                    "model": name,
                    "request": seen[key],
                    "from_primary": int(
                        r.get("environment_origin") == "sealed_primary"
                    ),
                    "first": int(not duplicate),
                    "tokens": r["usage"]["total_tokens"],
                    "seconds": r["elapsed"],
                    **{
                        f: int(val[f])
                        for f in (
                            "parsed",
                            "correct",
                            "adopted",
                            "target",
                            "exact",
                            "supported",
                            "abstain",
                            "attribution_error",
                        )
                    },
                }
            )
            if len(rows) % 18 == 0:
                print(name, len(rows), len(seen), flush=True)
        write(out / f"v4-grid-{name}.csv", rows)
        write(
            out / f"v4-grid-{name}-summary.csv",
            aggregate(rows, ("model", "mode", "arm"), ("parsed", "correct", "adopted")),
        )

    if verify_only:
        execute(model, None)
    else:
        serial(
            root.parents[1] / "GEO-AUTONOMOUS-RD-004",
            Path(os.environ["GEO_MVP_SMALL_MODEL"]),
            execute,
        )


if __name__ == "__main__":
    root, out = map(Path, sys.argv[1:3])
    mode = sys.argv[3]
    if mode == "panel":
        panel(root, out)
    else:
        responses(root, out, mode, verify_only="--verify-only" in sys.argv)
