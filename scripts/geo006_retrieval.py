"""Post-lock retrieval sensitivity only. No generation or policy feedback."""

import sys
from collections import Counter
from pathlib import Path

from geo.application.unified_competition import replay
from geo.experiments.geo006_scoring import BUDGET, _bind, visible_rivals
from scripts.bt2_environment import model_provider, rank_for
from scripts.bt4_slices import packed
from scripts.bt5_env import tokenizer_units
from scripts.fix001_mechanism import Cosine
from scripts.geo001_recount import read, require, rows, write
from scripts.geo006_audit import EXT, R2, material

ENGINES = ("GE-02", "GE-03", "GE-04")


def slots():
    return [
        (r["family"], int(r["ordinal"]), i)
        for r in rows(R2 / "offers.csv")
        if r["prior"] == "1"
        for i in (1, 2)
    ]


def measure(units, blocks, order, binding):
    require(
        len(order) == len(set(order)) and set(order) <= blocks.keys(), "invalid order"
    )
    parts, used = packed(units, blocks, order, BUDGET)
    rank = next(
        (
            i
            for i, k in enumerate(order, 1)
            if k.startswith("T") and binding in blocks[k]
        ),
        0,
    )
    hit = any(k.startswith("T") and binding in s for k, s in parts)
    return rank, int(hit), used


def local(panel, receipts, software):
    import numpy as np

    data, groups = material(panel, receipts)
    u = tokenizer_units()
    jobs = []
    texts = {}
    for k, n, i in slots():
        c, items = groups[k]
        q = c.questions[i - 1]
        rivals = visible_rivals(c, data)[i - 1]
        binding = _bind(c.source, q)
        if not binding:
            continue
        for role, body in (("before", c.source), ("after", replay(c.source, items[n]))):
            blocks = {
                f"T{j}": s
                for j, s in enumerate(u.chunks(body, BUDGET, "paragraph"))
                if s.strip()
            }
            blocks.update({f"C{j}": u.prefix(s, BUDGET) for j, s in enumerate(rivals)})
            jobs.append((k, n, i, role, q, blocks, binding.text))
            texts.update(dict.fromkeys([q, *blocks.values()]))
    provider, _ = model_provider(software)
    try:
        keys = list(texts)
        for j in range(0, len(keys), 4):
            group = keys[j : j + 4]
            for value, v in zip(group, provider.embed_texts(group), strict=True):
                vec = np.asarray(v, dtype=np.float32)
                require(
                    np.isfinite(vec).all() and np.linalg.norm(vec) > 0,
                    "invalid embedding",
                )
                texts[value] = vec
    finally:
        provider.close()
    print("distinct embedded strings", len(texts))
    index = Cosine(texts)
    out = []
    for k, n, i, role, q, blocks, binding in jobs:
        for engine in ENGINES:
            order = rank_for(engine, q, blocks, index if engine != "GE-02" else None)
            rank, hit, used = measure(u, blocks, order, binding)
            out.append(
                {
                    "family": k,
                    "ordinal": n,
                    "question": i,
                    "role": role,
                    "engine": engine,
                    "rank": rank,
                    "visible": hit,
                    "used": used,
                }
            )
    return out


def validate(data):
    eligible = set(slots())
    q = {
        (r["family"], r["ordinal"], r["index"]): r
        for r in read(R2 / "visible.json")
        if r["status"] == "BOUND"
        and (r["family"], r["ordinal"], r["index"]) in eligible
    }
    seen = {}
    for row in data:
        key = row["family"], int(row["ordinal"]), int(row["question"])
        engine = row["engine"]
        role = row["role"]
        result = tuple(int(row[f]) for f in ("rank", "visible", "used"))
        rank, hit, used = result
        require(
            key in q
            and engine in ENGINES
            and role in ("before", "after")
            and (key, engine, role) not in seen,
            "unknown or duplicate",
        )
        require(hit in (0, 1) and rank >= hit and 0 < used <= BUDGET, "invalid metrics")
        if engine == "GE-02":
            ref = q[key][role]
            require(
                result == (ref["rank"] or 0, ref["visible"], ref["used"]),
                "frozen ranking drift",
            )
        seen[key, engine, role] = result
    require(len(eligible) == 24 and len(seen) == 6 * len(q), "coverage")
    print("bound", len(q), "unbound", len(eligible) - len(q))
    for engine in ENGINES:
        for j in (0, 1):
            print(
                engine,
                ("rank", "visible")[j],
                Counter(
                    (seen[k, engine, "before"][j], seen[k, engine, "after"][j])
                    for k in q
                ),
            )


if __name__ == "__main__":
    path = EXT / "retrieval.csv"
    if len(sys.argv) > 1:
        table = local(*map(Path, sys.argv[1:]))
        validate(table)
        write(path, table)
    else:
        validate(rows(path))
