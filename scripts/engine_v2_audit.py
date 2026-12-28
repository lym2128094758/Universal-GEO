"""Standard-library reconstruction of public tables. Does not require private text."""

import csv
from collections import Counter, defaultdict
from math import comb, isclose
from pathlib import Path
from statistics import mean


def run(base):
    def read(name):
        with (base / name).open(encoding="utf-8-sig") as f:
            return list(csv.DictReader(f))

    rows = read("scores.csv")
    assert len(rows) == len({(r["family"], r["arm"], r["role"]) for r in rows})
    obs = defaultdict(dict)
    for r in rows:
        obs[r["role"], r["arm"]][r["family"]] = r
    for m in read("outcomes.csv"):
        d = obs[m["role"], m["arm"]]
        assert len(d) == int(m["n"])
        for k in ("changed", "correct", "adopted", "parsed", "fact", "hit"):
            assert sum(int(v[k]) for v in d.values()) == int(m[k])
    for f, r in obs["0", "A9"].items():

        def value(z):
            return int(z["correct"]) + int(z["adopted"])

        assert value(r) == max(value(obs["0", f"A{i}"][f]) for i in range(9))
    pairs = read("paired.csv")
    for r in pairs:
        col = r["metric"]
        a = obs["0", "A7"]
        b = obs["0", r["base"]]
        diff = [int(a[f][col]) - int(b[f][col]) for f in a]
        w, l = diff.count(1), diff.count(-1)
        assert (w, l) == (int(r["win"]), int(r["loss"])) and isclose(
            mean(diff), float(r["delta"]), abs_tol=1e-10
        )
        assert isclose(
            float(r["p"]),
            min(
                1,
                2 * sum(comb(w + l, k) for k in range(min(w, l) + 1)) / 2 ** (w + l),
            ),
        )
    for r in pairs[:4]:
        p = float(r["p"])
        vals = [float(z["p"]) for z in pairs[:4]]
        assert isclose(
            float(r["holm"]),
            min(1, max(t * sum(v >= t for v in vals) for t in vals if t <= p)),
        )
    oof = read("oof.csv")
    assert (
        len(oof) == 139
        and len({z["family"] for z in oof})
        == len({(z["family"], z["fold"]) for z in oof})
        == 99
    )
    for m in read("metrics.csv"):
        assert isclose(
            mean(abs(float(z["y"]) - float(z[m["model"]])) for z in oof),
            float(m["mae"]),
        )
    for r in read("rank_metrics.csv"):
        sub = [x for x in read("ranking.csv") if x["policy"] == r["policy"]]
        assert len(sub) == 99 and isclose(
            mean(float(z["gain"]) for z in sub), float(r["gain"])
        )
    width = read("../engine-v2-b/width.csv")
    assert Counter(min(3, int(r["width"])) for r in width if r["split"] == "test") == {
        0: 11,
        1: 2,
        2: 12,
        3: 95,
    }
    assert {r["family"] for r in width if r["split"] == "test"} == set(obs["0", "A0"])
    return len(rows), len({r["request"] for r in rows})


if __name__ == "__main__":
    print(run(Path("research/review/engine-v2-c")))
