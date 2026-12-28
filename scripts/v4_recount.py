"""A separate implementation using SciPy for exact tests and NumPy for paired resampling."""

import collections
import csv
import math
import sys
from pathlib import Path

import numpy as np
from scipy.stats import binom, binomtest


def verify(dest):
    if not __debug__:
        raise RuntimeError("assertions required for independent audit")

    def records(name):
        with (dest / f"trial-{name}.csv").open(encoding="utf8", newline="") as fp:
            return list(csv.DictReader(fp))

    def close(a, b):
        assert math.isclose(float(a), float(b), rel_tol=1e-10, abs_tol=1e-10), (a, b)

    rows = records("scores")
    gates = records("articles")
    requests = records("requests")
    assert [int(x["done"]) for x in records("progress")] == [260, 36, 40]
    by = collections.defaultdict(dict)
    for z in rows:
        key = (z["queue"], z["model"], z["role"], z["arm"])
        assert z["family"] not in by[key]
        by[key][z["family"]] = z
    assert len(by) == 145 and len(rows) == 15167 and len(gates) == 8700
    totals = records("totals")
    assert len(totals) == 145
    for z in totals:
        group = list(by[z["queue"], z["model"], z["role"], z["arm"]].values())
        close(z["n"], len(group))
        for m in set(z) - {"queue", "model", "role", "arm", "n", "unique_requests"}:
            close(z[m], sum(int(x[m]) for x in group))
        close(z["unique_requests"], len({x["rid"] for x in group}))
    effects = records("effects")
    assert len(effects) == 700
    corrected = []
    for row in effects:
        q, m, r, a, k = [row[j] for j in ["queue", "model", "role", "arm", "metric"]]
        left = by[q, m, r, "V4"]
        right = by[q, m, r, a]
        assert set(left) == set(right)
        fam = sorted(
            k
            for k in left
            if row["mode"] == "all" or left[k]["parsed"] == right[k]["parsed"] == "1"
        )
        d = [int(left[x][k]) - int(right[x][k]) for x in fam]
        close(row["n"], len(d))
        close(row["wins"], d.count(1))
        close(row["losses"], d.count(-1))
        close(row["ties"], d.count(0))
        close(row["left"], sum(int(left[x][k]) for x in fam))
        close(row["right"], sum(int(right[x][k]) for x in fam))
        if int(row["right"]):
            close(row["relative"], sum(d) / int(row["right"]))
        else:
            assert not row["relative"]
        if d:
            close(row["pp"], 100 * np.mean(d))
            if len(set(d)) > 1:
                # An independent path samples values rather than sampling family indices.
                b = np.random.default_rng(73027).choice(
                    d, size=(10000, len(d)), replace=True
                )
                lo, hi = np.percentile(b.mean(axis=1) * 100, [2.5, 97.5])
            else:
                lo = hi = 100 * d[0]
            close(row["low_pp"], lo)
            close(row["high_pp"], hi)
        confirm = (q, m, r, k, row["mode"]) == (
            "main",
            "qwen25_15b",
            "0",
            "adopted",
            "all",
        ) and a in ["A3", "A0", "rawGEO", "V3"]
        if not confirm:
            assert not row["p_exact"] and not row["p_holm"]
        else:
            n = sum(abs(x) for x in d)
            prob = binomtest(d.count(1), n).pvalue if n else 1
            close(row["p_exact"], prob)
            if a == "A3":
                assert not row["p_holm"]
                print("primary", row)
            else:
                corrected.append((prob, a, row["p_holm"]))
    assert len(corrected) == 3
    last = 0
    for i, (prob, a, p_adj) in enumerate(sorted(corrected)):
        last = max(last, min(1, (3 - i) * prob))
        close(p_adj, last)
    for z in records("costs"):
        pool = [
            r for r in requests if all(r[m] == z[m] for m in ["queue", "model", "kind"])
        ]
        close(z["seconds"], math.fsum(float(r["elapsed"]) for r in pool))
        close(z["tokens"], sum(int(r["tokens"]) for r in pool))
        close(z["distinct_calls"], len({r["rid"] for r in pool}))
    for z in records("gates"):
        panel = [r for r in gates if r["queue"] == z["queue"] and r["arm"] == z["arm"]]
        close(z["modified"], sum(r["changed"] == "1" for r in panel))
        close(z["original"], sum(r["changed"] == "0" for r in panel))
        close(z["kept"], sum(int(r["kept"]) for r in panel))
        close(z["review"], sum(r["gate"] == "REVIEW" for r in panel))
        close(z["hard"], sum(r["gate"] == "BLOCK" for r in panel))
    d = np.arange(261)
    for row in records("power"):
        p = (0.1 + float(row["difference"])) / 0.2
        crit = binom.ppf(0.025, d, 0.5) - 1
        positive = binom.cdf(crit, d, 1 - p)
        negative = binom.cdf(crit, d, p)
        close(row["exact_positive"], np.dot(positive, binom.pmf(d, 260, 0.1)))
        close(
            row["exact_reject_either"],
            np.dot(positive + negative, binom.pmf(d, 260, 0.1)),
        )
    print(
        "verified",
        len(rows),
        "scores",
        len(effects),
        "effects",
        len(requests),
        "requests",
        len(gates),
        "articles",
    )


if __name__ == "__main__":
    verify(Path(sys.argv[1]))
