"""Family-first, frozen fact coverage and literal paragraph controls for read-only arms."""

import argparse
from math import comb
from pathlib import Path

from scripts.rd2_audit225 import fingerprint, read, store
from scripts.rd2_evaluate271 import (
    BUDGETS,
    SPLITS,
    paired_interval,
    pieces,
    rank,
    shown,
)
from scripts.rd3_runner import code_hash, execute, file_hash


def clean(s):
    return "".join(s.split())


def visible(packed, required):
    facts = {clean(x) for x in required}
    if not facts or "" in facts:
        raise ValueError("No evidence denominator")
    return sum(any(f in clean(part) for _, part in packed) for f in facts) / len(facts)


def assess(text, q, ref, para):
    result = {}
    for method in SPLITS:
        corpus = {
            f"T{i:05}": s for i, s in enumerate(pieces(text, method)) if s.strip()
        }
        order = [r["key"] for r in rank(q, corpus, None)["bm25"]]
        for budget in BUDGETS:
            packed, used = shown(corpus, order, budget)
            result[f"{method}/{budget}"] = {
                "hit": int(visible(packed, [ref])),
                "legacy": int(visible(packed, [para])),
                "tokens": used,
            }
    return result


def arms(t, r):
    choices = r["options"]
    picked = next((o for o in choices if o["operation"] == r["selected"]), None)
    single = choices[0] if choices else None
    double = r["second"]

    def passed(c):
        return (
            c
            and c["verdict"] == "PASS"
            and c.get("independent", {}).get("status") == "SOURCE_EXACT"
        )

    ok = picked["text"] if passed(picked) else t
    return {
        "A0": t,
        "A4": single["text"] if passed(single) else t,
        "A6": ok,
        "A7": double["text"] if passed(picked) and passed(double) else ok,
        "A8": r["retained"],
        "A9": t,
    }


def exact(w, l):
    n = w + l
    return min(1, 2 * sum(comb(n, i) for i in range(min(w, l) + 1)) / 2**n)


def summarize(rows, field="hit", arm="A6"):
    cells = {}
    for key in rows[0]["values"]["A0"]:
        base = [r["values"]["A0"][key][field] for r in rows]
        now = [r["values"][arm][key][field] for r in rows]
        changes = [a - b for a, b in zip(now, base, strict=True)]
        w, l = changes.count(1), changes.count(-1)
        edited = [v for v, r in zip(changes, rows, strict=True) if r["changed"][arm]]
        cells[key] = {
            "n": len(rows),
            "before": sum(base),
            "after": sum(now),
            "wins": w,
            "losses": l,
            "mean": sum(changes) / len(rows),
            "ci": paired_interval(changes),
            "p": exact(w, l),
            "edited": len(edited),
            "edited_delta": sum(edited) / len(edited) if edited else None,
        }
    prior = 0
    for i, r in enumerate(sorted(cells.values(), key=lambda x: x["p"])):
        prior = max(prior, min(1, r["p"] * (len(cells) - i)))
        r["holm"] = prior
    return cells


def main(root):
    protocol = root / "protocols/RD3-P1"
    out = root / "BUILD-361"
    corpus = root / "BUILD-317/corpus-local.json"
    labels = root / "BUILD-317/labels-local.json"
    if any(
        file_hash(p) != read(protocol / "dataset_manifest.json")[k]
        for p, k in ((corpus, "source"), (labels, "labels"))
    ):
        raise ValueError("Frozen inputs changed")
    refs = read(labels)
    docs = read(corpus)
    inputs = [root / "BUILD-327/jobs" / f"{i:05}.json" for i in range(len(docs))]

    def observation(i):
        doc = docs[i]
        q = doc["queries"][0]
        r = read(inputs[i])["result"]
        key = r["family"]
        label = refs[key][0]
        if (
            doc["family"] != key
            or label["query"] != q
            or fingerprint(doc["text"]) != r["report"]["version"]
        ):
            raise ValueError("Crossed assignment")
        a, b = label["source_span"]
        if doc["text"][a:b] != label["fact"]:
            raise ValueError("Detached evidence")
        versions = arms(doc["text"], r)
        cache = {}
        cells = {}
        for arm, text in versions.items():
            if text not in cache:
                cache[text] = assess(text, q, label["fact"], label["condition_context"])
            cells[arm] = cache[text]
        return {
            "family": key,
            "sector": doc["sector"],
            "changed": {k: v != doc["text"] for k, v in versions.items()},
            "values": cells,
        }

    sig = {
        "protocol": code_hash(sorted(protocol.glob("*"))),
        "code": code_hash(
            [
                Path("scripts/rd3_measure361.py"),
                Path("scripts/rd2_evaluate271.py"),
                Path("scripts/evaluate_real119.py"),
                Path("src/geo/experiments/local_pilot_retrieval.py"),
            ]
        ),
        "inputs": code_hash(inputs),
    }
    rows = execute(out / "jobs", list(range(len(docs))), sig, observation)
    summary = {
        "all": summarize(rows),
        "paragraph_reference": summarize(rows, "legacy"),
        "arms": {},
        "sectors": {},
    }
    for arm in rows[0]["values"]:
        summary["arms"][arm] = summarize(rows, arm=arm)["paragraph/256"]
    for sector in sorted({r["sector"] for r in rows}):
        summary["sectors"][sector] = summarize(
            [r for r in rows if r["sector"] == sector]
        )["paragraph/256"]
    store(out / "aggregate.json", summary)
    print(summary["arms"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    main(p.parse_args().root)
