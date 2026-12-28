"""Reconstruct retrieval, prompt binding, and scores from local responses."""

import sys
from collections import Counter, defaultdict
from math import comb
from pathlib import Path

import numpy as np

from geo.build_lab.mvp_engine import profile, prompt, retrieve
from geo.build_strategy import fingerprint
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash
from scripts.rd4_matrix421 import split
from scripts.rd4_score471 import score


def analyze(root, dest):
    dest.mkdir(exist_ok=True, parents=True)
    cfg = read(root / "protocol-v2-r1.json")
    for k, h in cfg["inputs"].items():
        if file_hash(root / "sealed" / k) != h:
            raise ValueError("input")
    docs = [
        d for d in read(root / "sealed/design.json") if cfg["split"][d["id"]] == "test"
    ]
    refs = read(root / "sealed/hidden-local.json")
    lock = read(root / "choices-lock.json")
    assert len(lock) == len(docs) == 120
    records = []
    seen = {}
    counts = Counter()
    for d in docs:
        k = d["id"]
        f = root / "choices" / (k + ".json")
        assert file_hash(f) == lock[k]
        z = read(f)
        pool = z["texts"]
        grp = [x for x in docs if x["sector"] == d["sector"]]
        i = grp.index(d)
        peers = {f"C{j}": grp[(i + j + 1) % len(grp)]["text"] for j in range(2)}
        body = {}
        for row in read(root / "answers" / f.name):
            a = row["arm"]
            role = row["role"]
            ref = refs[k]["hidden"][role]
            snap = retrieve(
                profile("GE-02", budget=256, competitor_count=2),
                ref["query"],
                split(pool[a]) | peers,
            )
            snap.setdefault("condition", "positive")
            receipt = read(root / "cache" / (row["request"] + ".json"))
            assert fingerprint(prompt(ref["query"], snap)) == receipt["prompt_hash"]
            m = score(receipt["raw"], receipt["finish"], snap, ref)
            assert all(
                m[n] == row[n]
                for n in ["correct", "adopted", "parsed", "fact", "scope"]
            )
            records.append(
                {
                    "family": k,
                    "sector": d["sector"],
                    "arm": a,
                    "role": role,
                    "body": body.setdefault(pool[a], len(body)),
                    "request": seen.setdefault(row["request"], len(seen)),
                    "changed": int(pool[a] != d["text"]),
                    "selection": z["choices"].get(a, "raw"),
                    **{
                        n: int(row[n])
                        for n in ["correct", "adopted", "hit", "parsed", "fact"]
                    },
                    "conditional": row["conditional"],
                }
            )
            counts[a, role] += 1
        local = [
            r
            for r in records
            if r["family"] == k and r["role"] == 0 and r["arm"].startswith("A")
        ]
        assert len(local) == 9
        win = max(local, key=lambda r: (r["correct"] + r["adopted"], r["arm"] == "A0"))
        records.append(win | {"arm": "A9", "selection": win["arm"]})
    write(dest / "scores.csv", records)
    print("requests", len(seen), len(records))
    grouped = defaultdict(dict)
    for r in records:
        grouped[r["role"], r["arm"]][r["family"]] = r
    summary = []
    for (role, a), group in sorted(grouped.items()):
        summary.append(
            {
                "role": role,
                "arm": a,
                "n": len(group),
                **{
                    key: sum(x[key] for x in group.values())
                    for key in [
                        "changed",
                        "correct",
                        "adopted",
                        "hit",
                        "parsed",
                        "fact",
                    ]
                },
            }
        )
    write(dest / "outcomes.csv", summary)
    rng = np.random.default_rng(42026)
    rows = []
    for base in ["A0", "A4", "A3", "A2", "rawA2", "A5", "A6", "A8"]:
        for metric in ["correct", "adopted"]:
            v = grouped[0, "A7"]
            delta = np.array(
                [r[metric] - grouped[0, base][f][metric] for f, r in v.items()]
            )
            assert len(delta) == 120
            w, l = int(sum(delta > 0)), int(sum(delta < 0))
            p = min(
                1.0,
                2 * sum(comb(w + l, j) for j in range(min(w, l) + 1)) / 2 ** (w + l),
            )
            lo, hi = np.quantile(
                rng.choice(delta, (5000, len(delta))).mean(1), [0.025, 0.975]
            )
            rows.append(
                {
                    "base": base,
                    "metric": metric,
                    "win": w,
                    "loss": l,
                    "tie": len(v) - w - l,
                    "delta": delta.mean(),
                    "lo": lo,
                    "hi": hi,
                    "p": p,
                    "holm": None,
                }
            )
    prev = 0
    for i, r in enumerate(sorted(rows[:4], key=lambda x: x["p"])):
        prev = max(prev, min(1, r["p"] * (4 - i)))
        r["holm"] = prev
    write(dest / "paired.csv", rows)
    for row in rows[:4]:
        print(row)


if __name__ == "__main__":
    analyze(*map(Path, sys.argv[1:]))
