"""Offline secondary check of sealed texts, prompt hashes, answers, and contingency tables."""

import json
import sys
from collections import Counter
from math import comb
from pathlib import Path

from geo.build_lab.mvp_engine import profile, prompt, retrieve
from geo.build_strategy import fingerprint
from scripts.bt_history import read, table
from scripts.engine_v2_width import write
from scripts.rd3_runner import file_hash
from scripts.rd4_matrix421 import grade, split
from scripts.rd4_score471 import score


def check(root, model):
    design = read(root / "sealed/design.json")
    assert all(
        file_hash(root / "sealed" / n) == h
        for n, h in read(root / "protocol-v2-r1.json")["inputs"].items()
    )
    pins = read(
        root.parents[1] / "GEO-AUTONOMOUS-RD-004/protocols/RD4-P1/model_manifest.json"
    )
    choices = read(root / "selection-lock.json")
    labels = read(root / "sealed/hidden-local.json")
    rows = table(root / (model + "-scores.csv"))
    index = {(r["family"], int(r["role"]), r["arm"]): r for r in rows}
    assert len(rows) == len(index)
    requests = set()
    seen = Counter()
    assigned = set()
    for d in design:
        k = d["id"]
        seen[d["sector"]] += 1
        if model == "qwen3_8b" and seen[d["sector"]] > 4:
            continue
        f = root / "chosen" / (k + ".json")
        assert file_hash(f) == choices[k]
        vs = read(f)
        assert vs["A0"] == d["text"] and vs["simple"] == vs["A3"]
        group = [x for x in design if d["sector"] == x["sector"]]
        c = {
            f"C{j}": group[(group.index(d) + 1 + j) % len(group)]["text"]
            for j in range(2)
        }
        observations = read(root / model / f.name)
        for j, ref in enumerate(labels[k]["hidden"][: 1 if model == "qwen3_8b" else 2]):
            for a, t in vs.items():
                if not t or (j or model == "qwen3_8b") and a not in ("A0", "A3"):
                    continue
                assigned.add((k, j, a))
                r = index[k, j, a]
                snap = retrieve(
                    profile("GE-02", competitor_count=2), ref["query"], split(t) | c
                )
                msg = prompt(ref["query"], snap)
                key = fingerprint(
                    json.dumps(
                        [pins[model], "answer", msg, 165, 137, 0], ensure_ascii=False
                    )
                )
                record = read(root / "cache" / (key + ".json"))
                assert (
                    key
                    == record["key"]
                    == next(
                        x["request"]
                        for x in observations
                        if x["arm"] == a and x["role"] == j
                    )
                )
                assert (
                    record["prompt_hash"] == fingerprint(msg)
                    and record["model_version"] == pins[model]
                )
                requests.add(key)
                z = score(record["raw"], record["finish"], snap, ref)
                assert all(
                    int(z[m]) == int(r[m])
                    for m in (
                        "parsed",
                        "correct",
                        "adopted",
                        "target",
                        "supported",
                        "fact",
                        "named",
                        "exact",
                        "quote_without_use",
                        "attribution_error",
                    )
                )
                target = [
                    (snap["roles"][u], text)
                    for u, text in snap["parts"].items()
                    if snap["roles"][u].startswith("T")
                ]
                assert grade(target, ref)["hit"] == int(r["hit"])
    assert assigned == set(index)
    for r in table(root / (model + "-paired.csv")):
        j = int(r["name"] == "H3")
        a, b = ("rawA3", "gap") if r["name"] == "H4" else ("A3", "A0")
        metric = "correct" if r["name"] == "H2" else "adopted"
        z = Counter()
        for (k, i, u), x in index.items():
            if i != j or u != a or (k, j, b) not in index:
                continue
            y = index[k, j, b]
            if r["parsed"] == "1" and "0" in (x["parsed"], y["parsed"]):
                continue
            z[int(x[metric]) - int(y[metric])] += 1
        n = z[1] + z[-1]
        p = min(1, sum(comb(n, j) for j in range(min(z[1], z[-1]) + 1)) * 2 / 2**n)
        assert (z[1], z[-1], z[0]) == tuple(
            int(r[x]) for x in ("win", "loss", "tie")
        ) and abs(p - float(r["p"])) < 1e-12
    result = {
        "model": model,
        "assignments": len(rows),
        "families": len({r["family"] for r in rows}),
        "requests": len(requests),
        "mismatch": 0,
    }
    write(root / (model + "-recheck.csv"), [result])
    print(result)


if __name__ == "__main__":
    check(Path(sys.argv[1]), sys.argv[2])
