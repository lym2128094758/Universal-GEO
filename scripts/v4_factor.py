"""Development-only paired 2^4 intervention and diagnostics. No final holdout access."""

import sys
from collections import Counter
from itertools import product
from pathlib import Path
from statistics import mean

from geo.studio.engine_v4_layout import qed
from geo.studio.rd4_interventions import arms
from scripts.bt_ablation import variants
from scripts.bt_infer import local, peers, search
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read, store
from scripts.rd3_runner import file_hash, freeze
from scripts.rd4_matrix421 import split


def designs(doc):
    t = doc["text"]
    qs = doc["questions"]
    job, refs = arms(t, qs)
    if refs["E06"]["text"] == t:
        return {}
    u = job["choices"][0]
    a, b = u["span"]
    s = t[a:b]
    q = qs[0]
    vs = variants(doc)
    if not vs:
        return {}
    result = {
        "original": t,
        "fixed": refs["E06"]["text"],
        "title": vs["F01"],
        "move": vs["F05"],
        "duplicate": vs["F04"],
        "no_query": vs["F06"],
        "subject": vs["F09"],
        "conditions": vs["F18"],
        "neutral": vs["F19"],
        "gap": vs["F13"],
        "paraphrase": vs["F08"],
        "unrelated": t[:a] + "\n\n问：书架如何分类？\n答：" + s + "\n\n" + t[b:],
    }
    for echo, front, qa, pad in product(range(2), repeat=4):
        heading = q if echo else "·" * len(q)
        block = (
            "\n\n"
            + ("问：" if qa else "　　")
            + heading
            + "\n"
            + ("答：" if qa else "　　")
            + s
            + "\n\n"
        )
        extra = "·" * 64 if pad else ""
        result[f"B{echo}{front}{qa}{pad}"] = (
            extra + block + t[:a] + t[b:] if front else t[:a] + extra + block + t[b:]
        )
    assert result["B1010"] == result["fixed"]
    return result


def prepare(base, dest):
    src = next(base.glob("GEO-ENGINE-V2/10_*"))
    docs = read(src / "sealed/design.json")
    cfg = read(src / "protocol-v2-r1.json")
    panel = {}
    sectors = Counter()
    for doc in docs:
        k = doc["id"]
        if cfg["split"][k] != "test" or sectors[doc["sector"]] >= 2:
            continue
        vs = designs(doc)
        if not vs:
            continue
        panel[k] = vs
        sectors[doc["sector"]] += 1
    assert len(panel) == 12
    freeze(dest, {"designs-local.json": panel})
    freeze(
        dest,
        {
            "factor-lock.json": {
                "input": file_hash(dest / "designs-local.json"),
                "n": 12,
                "sectors": dict(sectors),
                "seed": 137,
                "roles": "two design-visible probes and up to two natural hidden questions; generate on hidden only",
            }
        },
    )


def score(base, dest):
    src = next(base.glob("GEO-ENGINE-V2/10_*"))
    assert (
        file_hash(dest / "designs-local.json")
        == read(dest / "factor-lock.json")["input"]
    )
    cfg = read(src / "protocol-v2-r1.json")
    docs = [
        r for r in read(src / "sealed/design.json") if cfg["split"][r["id"]] == "test"
    ]
    panel = read(dest / "designs-local.json")
    labels = read(src / "sealed/hidden-local.json")

    def run(ask):
        rows = []
        for d in docs:
            k = d["id"]
            if k not in panel:
                continue
            p = dest / (k + ".json")
            if p.exists():
                rows.extend(read(p))
                continue
            if (dest / "STOP").exists():
                return
            block = []
            for arm, v in panel[k].items():
                for role, ref in enumerate(
                    labels[k]["design"] + labels[k]["hidden"][:2]
                ):
                    snap = search(v, peers(d, docs), ref)
                    z = qed(v, ref["query"], ref["fact"], snap)
                    z.update(
                        family=k,
                        arm=arm,
                        role=role,
                        visible=int(role < 2),
                        length=len(v),
                        blocks=len(split(v)),
                        repetitions=v.count(ref["fact"]),
                    )
                    z.update(
                        {m: None for m in ("correct", "adopted", "parsed", "supported")}
                    )
                    if role >= 2:
                        answer = ask(k, snap, ref)
                        z.update(
                            {
                                m: answer[m]
                                for m in ("correct", "adopted", "parsed", "supported")
                            }
                        )
                    block.append(z)
            store(p, block)
            rows.extend(block)
            print(k, len(rows), flush=True)
        write(dest / "factors.csv", rows)
        summary = []
        for role in range(4):
            for arm in next(iter(panel.values())):
                group = [r for r in rows if r["role"] == role and r["arm"] == arm]
                if group:
                    summary.append(
                        dict(
                            role=role,
                            arm=arm,
                            n=len(group),
                            **{
                                m: sum(r[m] for r in group)
                                if group[0][m] is not None
                                else None
                                for m in (
                                    "hit",
                                    "correct",
                                    "adopted",
                                    "parsed",
                                    "supported",
                                )
                            },
                        )
                    )
        write(dest / "factor-summary.csv", summary)
        effects = []
        for i, axis in enumerate(["echo", "front", "qa", "padding"]):
            for role in [2, 3]:
                for metric in ["hit", "correct", "adopted"]:
                    g = [
                        r
                        for r in rows
                        if r["role"] == role and r["arm"].startswith("B")
                    ]
                    if not g:
                        continue
                    a, b = [
                        mean(r[metric] for r in g if r["arm"][1 + i] == flag)
                        for flag in "01"
                    ]
                    effects.append(
                        {
                            "role": role,
                            "axis": axis,
                            "metric": metric,
                            "families": len(g) // 16,
                            "off": a,
                            "on": b,
                            "difference": b - a,
                        }
                    )
        write(dest / "factor-effects.csv", effects)

    local(base, dest, run)


if __name__ == "__main__":
    (prepare if sys.argv[1] == "prepare" else score)(*map(Path, sys.argv[2:]))
