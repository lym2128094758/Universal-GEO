"""Reproduce core reported counts using only the standard library and public CSVs."""

import csv
import json
from collections import Counter, defaultdict
from math import comb
from pathlib import Path


def verify(base):
    def read(name):
        with (base / (name + ".csv")).open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    def ensure(b, msg):
        if not b:
            raise ValueError(msg)

    result = {}
    for source, expected in [
        ("qwen25_15b", (204, 24, 36)),
        ("qwen3_8b", (24, 5, 7)),
        ("cmrc", (24, 4, 7)),
    ]:
        rows = read(source + "-scores")
        index = {(r["family"], r["role"], r["arm"]): r for r in rows}
        ensure(len(index) == len(rows), "duplicate assignment")
        ensure(
            all(
                0 <= int(r["adopted"]) <= int(r["correct"]) <= int(r["parsed"]) <= 1
                for r in rows
            ),
            "score hierarchy",
        )
        groups = defaultdict(dict)
        for r in rows:
            if r["role"] == "0":
                groups[r["family"]][r["arm"]] = int(r["adopted"])
        counts = (
            len(groups),
            *(sum(x[a] for x in groups.values()) for a in ("A0", "A3")),
        )
        ensure(counts == expected, "unexpected totals")
        diffs = Counter(x["A3"] - x["A0"] for x in groups.values())
        w, l = diffs[1], diffs[-1]
        p = min(1, 2 * sum(comb(w + l, i) for i in range(min(w, l) + 1)) / 2 ** (w + l))
        row = read(source + "-paired")[0]
        ensure(
            (w, l, diffs[0]) == tuple(int(row[m]) for m in ["win", "loss", "tie"])
            and abs(p - float(row["p"])) < 1e-12,
            "paired check",
        )
        result[source] = {
            "n": counts[0],
            "original": counts[1],
            "fixed": counts[2],
            "win": w,
            "loss": l,
            "tie": diffs[0],
            "p": p,
        }
    candidates = read("candidates")
    families = read("families")
    ensure(len({r["family"] for r in families}) == len(families) == 180, "family count")
    ensure(
        len({(r["family"], r["idx"]) for r in candidates}) == len(candidates) == 2253,
        "candidate count",
    )
    per = defaultdict(list)
    for r in candidates:
        per[r["family"]].append(r)
    for f in families:
        g = per[f["family"]]
        ensure(len(g) == int(f["unique"]), "missing candidate")
        for field in ("wp", "proof", "joint", "any_drop", "rank", "zero", "positive"):
            ensure(sum(int(z[field]) for z in g) == int(f[field]), "broken funnel")
    result["funnel"] = {
        field: sum(int(r[field]) for r in families)
        for field in ("raw", "unique", "joint", "rank", "positive")
    }
    ensure(
        list(result["funnel"].values()) == [2605, 2253, 21, 16, 5], "decision mismatch"
    )
    v = read("conflicts")
    ensure(
        len(v) == 750
        and not any(r["label"] == "danger" and r["operation"] == "PROVED" for r in v),
        "unsafe proof",
    )
    result["safe_proved"] = {
        k: sum(r["label"] == "safe" and r[k] == "PROVED" for r in v)
        for k in ("joint", "operation", "nli")
    }
    ensure(list(result["safe_proved"].values()) == [25, 285, 169], "proof count")
    sparse = read("sparse-oof")
    ensure(
        len(sparse) == 471 and sum(float(r["observed"]) == 0 for r in sparse) == 395,
        "reward count",
    )
    result["mae"] = {}
    for z in read("sparse-metrics"):
        name = z["model"]
        score = sum(abs(float(r[name]) - float(r["observed"])) for r in sparse) / len(
            sparse
        )
        ensure(abs(score - float(z["mae"])) < 1e-10, "mae mismatch")
        result["mae"][name] = score
    return result


if __name__ == "__main__":
    print(
        json.dumps(
            verify(
                Path(__file__).resolve().parents[1] / "research/review/breakthrough001"
            ),
            indent=2,
        )
    )
