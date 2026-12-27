"""Post-hoc selector and four-cell decomposition. Run from the unpacked source root."""

import argparse
from collections import Counter
from pathlib import Path

from geo.build_learning.methods import attribution
from scripts.rd2_audit225 import read, store
from scripts.rd2_evaluate271 import paired_interval
from scripts.rd2_replay279 import pack
from scripts.rd3_measure361 import clean, exact, visible
from scripts.rd3_planner383 import choices
from scripts.rd3_runner import code_hash, execute, file_hash


def observe(t, q):
    return list(pack(t, q)[1].items())


def select(doc, r):
    t = doc["text"]
    q, *others = doc["queries"]
    opt = choices(t, r)
    if "P" not in opt:
        return "NO_OPTION"
    c = next(c for c in r["options"] if c["operation"] == r["selected"])
    u = next(x for x in r["report"]["units"] if x["id"] == c["evidence"][0])
    a, b = u["block_span"]
    if visible(observe(t, q), [u["text"]]):
        return "ALREADY_VISIBLE"
    after = observe(opt["P"], q)
    if visible(after, [u["text"], t[a:b]]) != 1:
        return "INCOMPLETE_BLOCK"
    for other in others:
        packed = observe(opt["P"], other)
        for _, seg in observe(t, other):
            if clean(seg) and not visible(packed, [seg]):
                return "SECONDARY_LOSS_RISK"
    return "P"


def run(root):
    out = root / "BUILD-399"
    proto = root / "protocols/RD3-P4"
    corpus = root / "BUILD-317/corpus-local.json"
    labels = root / "BUILD-317/labels-local.json"
    manifest = read(proto / "dataset_manifest.json")
    if (
        file_hash(corpus) != manifest["source"]
        or file_hash(labels) != manifest["labels"]
    ):
        raise ValueError("Mismatched corpus")
    docs = read(corpus)
    inputs = [root / f"BUILD-327/jobs/{i:05}.json" for i in range(len(docs))]

    def work(i):
        r = read(inputs[i])["result"]
        doc = docs[i]
        if r["family"] != doc["family"] or doc["queries"][0] != r["report"]["query"]:
            raise ValueError("Wrong version")
        result = select(doc, r)
        return {"family": doc["family"], "result": result}

    rows = execute(
        out / "choices",
        list(range(len(docs))),
        {
            "inputs": code_hash(inputs),
            "code": code_hash(
                [
                    Path(__file__),
                    Path("scripts/rd3_planner383.py"),
                    Path("scripts/rd3_measure361.py"),
                    Path("scripts/rd2_replay279.py"),
                ]
            ),
            "protocol": code_hash(sorted(proto.glob("*"))),
        },
        work,
    )
    tests = read(root / "BUILD-361/ablation/observations-local.json")
    stats = {}
    for name, key, suffix in [
        ("sentence", "hit", ""),
        ("paragraph", "context", ""),
        ("other", "hit", "_other"),
        ("alternate", "hit", "_no_hint"),
    ]:
        delta = []
        base = 0
        for r, g in zip(rows, tests, strict=True):
            if r["family"] != g["family"]:
                raise ValueError("Crossed evaluation")
            o = g["observation"]
            if "original" + suffix not in o:
                continue
            a = o["original" + suffix][key]
            b = o[("context" if r["result"] == "P" else "original") + suffix][key]
            base += a
            delta.append(b - a)
        w, l = delta.count(1), delta.count(-1)
        stats[name] = {
            "n": len(delta),
            "before": base,
            "after": base + sum(delta),
            "wins": w,
            "losses": l,
            "ci": paired_interval(delta),
            "p": exact(w, l),
        }
    factorial = {}
    for field in ("hit", "context"):
        result = Counter()
        for j in tests:
            o = j["observation"]
            a = attribution(
                {
                    frozenset(s): o[k][field]
                    for s, k in [
                        ("", "original"),
                        ("I", "sentence_only"),
                        ("Q", "context"),
                        ("IQ", "qa"),
                    ]
                }
            )
            result.update(a["shapley"])
            result.update(a["interaction"])
        factorial[field] = dict(result)
    summary = {
        "choices": dict(Counter(x["result"] for x in rows)),
        "metrics": stats,
        "attribution_totals": factorial,
    }
    store(out / "aggregate.json", summary)
    print(summary)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    run(p.parse_args().root)
