"""Two-stage offline choices. Annotation reversibility is not an answer correctness proof."""

import argparse
import math
import random
from pathlib import Path
from statistics import mean

from geo.build_planning import plan
from geo.build_strategy import fingerprint
from geo.studio.rd3_evidence import pairs
from scripts.rd2_audit225 import read, store
from scripts.rd2_evaluate271 import BUDGETS, rank, shown
from scripts.rd3_runner import code_hash, execute
from scripts.rd4_matrix421 import grade, metrics, split

ARMS = ("E00", "E06", "E09", "E18")


def reversible(t, x, arm, qs):
    if arm == "E00":
        return x["text"] == t
    if arm not in ARMS or x["status"] != "PASS" or x.get("order") or "patch" not in x:
        return False
    p = x["patch"]
    a, b = p["start"], p["end"]
    if (
        not 0 <= a < b <= len(t)
        or t[a:b] != p["before"]
        or t[:a] + p["after"] + t[b:] != x["text"]
    ):
        return False
    tags = ["问：" + q + "\n答：" for q in qs[:2]]
    if arm != "E18":
        return p["after"] == "\n\n" + tags[0] + p["before"] + "\n\n"
    v = p["after"]
    if tags[0] == tags[1]:
        return False
    for tag in tags:
        if v.count(tag) != 1:
            return False
        v = v.replace(tag, "", 1)
    return v == p["before"]


def select(values, t, qs, costs):
    keys = list(values)
    avg = {k: mean(v) for k, v in values.items()}
    risk = {k: min(v) for k, v in values.items()}
    cvar = {k: mean(sorted(v)[: math.ceil(len(v) / 4)]) for k, v in values.items()}

    def pick(f):
        return max(keys, key=lambda k: (f(k), -costs[k]))

    front = [
        k
        for k in keys
        if not any(
            all(x >= y for x, y in zip(values[j], values[k], strict=True))
            and avg[j] > avg[k]
            for j in keys
        )
    ]
    picks = {
        "NO_OP": "E00",
        "SHORT": "E06" if "E06" in keys else "E00",
        "PARAGRAPH": "E09" if "E09" in keys else "E00",
        "CHEAPEST": min(keys, key=costs.get),
        "RANDOM": random.Random("137:" + fingerprint(t)).choice(keys),
        "AVERAGE": pick(avg.get),
        "WORST": pick(lambda k: (risk[k], avg[k])),
        "LEX": pick(lambda k: (min(values[k][1:]) >= 0, values[k][0], avg[k])),
        "CVAR": pick(lambda k: (cvar[k], avg[k])),
        "ROBUST": pick(lambda k: avg[k] + risk[k] - 0.0001 * costs[k]),
        "PARETO": max(front, key=lambda k: avg[k] - costs[k] * 0.0001),
    }
    scores = {k: round(100000 * avg[k]) - costs[k] for k in keys}
    actions = []
    for k in keys[1:]:
        parent = "E09" if k == "E18" else "E00"
        actions.append(
            {
                "id": k,
                "gain": scores[k] - scores[parent],
                "after": [] if parent == "E00" else [parent],
                "excludes": [v for v in keys[1:] if v != k and "E06" in (v, k)],
                "cost": 1,
                "evidence": [fingerprint(t)],
                "queries": [fingerprint(qs[0])],
            }
        )
    problem = {
        "actions": actions,
        "article": fingerprint(t),
        "steps": 2,
        "budget": 2,
        "authorized": [fingerprint(t)],
        "queries": [fingerprint(qs[0])],
    }
    search = {}
    for pol in (
        "GREEDY",
        "STATIC_CP_SAT",
        "BEAM_SEARCH",
        "MEMOIZED_DP",
        "EXHAUSTIVE_SEARCH",
    ):
        r = plan(problem, pol, time_ms=1000, node_limit=128)
        picks[pol] = (r["operations"] or ["E00"])[-1]
        search[pol] = {
            k: r[k] for k in ("nodes", "status", "operations", "gain", "elapsed_ms")
        }
    return picks, search


def forecast(t, queries, anchor):
    chunks = split(t)
    outputs = []
    for q, (words, context) in zip(queries, anchor, strict=True):
        order = [r["key"] for r in rank(q, chunks, None)["bm25"]]
        parts = shown(chunks, order, 256)[0]
        data = set().union(*(pairs(s) for _, s in parts))
        outputs.append(
            0.65 * len(data & words) / max(1, len(words))
            + 0.35 * len(context & data) / max(1, len(context))
        )
    return outputs


def main(root):
    out = root / "BUILD-474"
    src = root / "BUILD-421"
    corpus = root / "BUILD-431/articles-local.json"
    docs = read(corpus)
    paths = sorted((src / "drafts").glob("0????.json"))
    identity = {
        "code": code_hash(
            [
                Path(__file__),
                Path("scripts/rd4_matrix421.py"),
                *sorted(Path("src/geo/build_planning").glob("*.py")),
            ]
        ),
        "data": code_hash([corpus, *paths]),
    }

    def choose(i):
        d = docs[i]
        t = d["text"]
        qs = d["queries"]
        x = read(paths[i])["result"]
        if x["family"] != d["family"] or x["diagnosis"]["version"] != fingerprint(t):
            raise ValueError("Detached family")
        edits = x["edits"]
        allowed = [a for a in ARMS if reversible(t, edits[a], a, qs)]
        if "E18" in allowed and "E09" not in allowed:
            allowed.remove("E18")
        chunks = [pairs(v) for v in split(t).values()]
        anchors = []
        for q in qs:
            terms = pairs(q)
            context = max(chunks, key=lambda c: len(c & terms))
            anchors.append((terms, context))
        raw = {k: forecast(edits[k]["text"], qs, anchors) for k in allowed}
        values = {
            k: [x - y for x, y in zip(v, raw["E00"], strict=True)]
            for k, v in raw.items()
        }
        costs = {k: len(edits[k]["text"]) - len(t) for k in allowed}
        picks, search = select(values, t, qs, costs)
        return {
            "family": d["family"],
            "group": d["group"],
            "partition": d["partition"],
            "costs": costs,
            "forecast": values,
            "choices": picks,
            "search": search,
            "authorized_for_save": False,
        }

    decisions = execute(out / "decisions", list(range(len(docs))), identity, choose)
    rows = []
    for i, r in enumerate(decisions):
        u = read(src / f"matrix/{i:05}.json")["result"]
        assert u["family"] == r["family"]
        m = {k: v["metrics"] for k, v in u["results"].items()}
        r["actual"] = m
        r["choices"]["HINDSIGHT"] = max(r["forecast"], key=lambda k: m[k]["net"])
        r["choices"]["GENERATOR"] = max(ARMS, key=lambda k: m[k]["net"])
        rows.append(r)
    store(out / "replay-local.json", rows)
    summary = {
        p: {
            **metrics([r["actual"][r["choices"][p]]["net"] for r in rows]),
            "edits": sum(r["choices"][p] != "E00" for r in rows),
            "hurt": sum(r["actual"][r["choices"][p]]["worst"] < 0 for r in rows),
        }
        for p in rows[0]["choices"]
    }
    store(out / "aggregate.json", summary)
    refs = read(root / "BUILD-431/labels-local.json")

    def sensitivity(i):
        d = docs[i]
        edits = read(paths[i])["result"]["edits"]
        rows = []
        for k in (*ARMS, "E16"):
            for mode in ("fixed", "section", "sentence", "paragraph"):
                docs2 = split(edits[k]["text"], mode)
                for j, q in enumerate(d["queries"][:2]):
                    ranked = [r["key"] for r in rank(q, docs2, None)["bm25"]]
                    for b in BUDGETS:
                        pack, used = shown(docs2, ranked, b)
                        rows.append(
                            {
                                "arm": k,
                                "mode": mode,
                                "qid": j,
                                "budget": b,
                                "used": used,
                                "chunks": len(docs2),
                                **grade(pack, refs[d["family"]][j]),
                            }
                        )
        return {"family": d["family"], "cells": rows}

    panel = read(root / "protocols/RD4-P1/split_manifest.json")["panel"]
    execute(
        out / "sensitivity",
        [i for i, d in enumerate(docs) if d["family"] in panel],
        identity | {"labels": code_hash([root / "BUILD-431/labels-local.json"])},
        sensitivity,
    )
    print(summary)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    main(p.parse_args().root)
