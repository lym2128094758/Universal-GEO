"""Local answer replay with sealed contextual inputs and per-request caching."""

import os
import sys
from pathlib import Path

from geo.build_lab.mvp_engine import profile, prompt, retrieve
from scripts.core002_generate import cached
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read, store
from scripts.rd4_matrix421 import grade, split
from scripts.rd4_models441 import serial
from scripts.rd4_score471 import score


def local(base, dest, callback, model="qwen25_15b"):
    prior = base / "GEO-AUTONOMOUS-RD-004"
    pins = read(prior / "protocols/RD4-P1/model_manifest.json")

    def run(name, client):
        if name != model:
            return

        def ask(k, snap, ref):
            msg = prompt(ref["query"], snap)
            r = cached(dest, client, pins[name], "answer", msg, 165, k)
            val = score(r["raw"], r["finish"], snap, ref)
            target = [
                (snap["roles"][j], v)
                for j, v in snap["parts"].items()
                if snap["roles"][j].startswith("T")
            ]
            m = grade(target, ref)
            return {
                "request": r["key"],
                "hit": m["hit"],
                "conditional": m["conditional"],
                "used": snap["used"],
                **{
                    x: int(val[x])
                    for x in (
                        "correct",
                        "adopted",
                        "parsed",
                        "target",
                        "exact",
                        "supported",
                        "quote_without_use",
                        "attribution_error",
                        "abstain",
                        "named",
                        "fact",
                    )
                },
            }

        callback(ask)

    serial(prior, Path(os.environ["GEO_MVP_SMALL_MODEL"]), run)


def peers(d, docs, n=2):
    group = [x for x in docs if x["sector"] == d["sector"]]
    i = group.index(d)
    return {f"C{j}": group[(i + j + 1) % len(group)]["text"] for j in range(n)}


def search(t, other, ref, budget=256, engine="GE-02", mode="paragraph"):
    return retrieve(
        profile(engine, budget=budget, competitor_count=len(other)),
        ref["query"],
        split(t, mode) | other,
    )


def dropped(root, out):
    docs = read(root / "sealed/design.json")
    refs = read(root / "sealed/hidden-local.json")

    def run(ask):
        rows = []
        for d in docs:
            k = d["id"]
            z = read(out / "records" / (k + ".json"))
            for i, r in enumerate(z["rows"]):
                if not r["gate"]["eligible"]:
                    continue
                for j, ref in enumerate(refs[k]["hidden"][:2]):
                    s = search(r["text"], peers(d, docs), ref)
                    a = ask(k, s, ref)
                    b = next(
                        y
                        for y in read(root / "answers3" / (k + ".json"))
                        if y["arm"] == "A0" and y["role"] == j
                    )
                    rows.append(
                        {
                            "family": k,
                            "idx": i,
                            "role": j,
                            "reason": "drop"
                            if not r["eligible"]
                            else "flat"
                            if not r["gain"]
                            else "edit",
                            "correct": a["correct"],
                            "adopted": a["adopted"],
                            "parsed": a["parsed"],
                            "dc": a["correct"] - b["correct"],
                            "da": a["adopted"] - b["adopted"],
                        }
                    )
                print(k, flush=True)
        write(out / "replay.csv", rows)
        store(out / "replay.json", rows)

    local(root.parents[1], out, run)


if __name__ == "__main__":
    dropped(*map(Path, sys.argv[1:]))
