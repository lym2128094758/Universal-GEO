"""Development-only, identical admissible menu, policy replay and out-of-fold ranking."""

import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean, pstdev

from geo.studio.engine_v3_guard import spans
from geo.studio.engine_v3_lab import locations, measure
from scripts.bt_history import ROOT, table
from scripts.engine_v2_width import write
from scripts.engine_v3_models import snapshot
from scripts.engine_v3_trial import select
from scripts.rd2_audit225 import read, store


def menu(base, dest):
    dev = next(base.glob("GEO-ENGINE-V3/14_*"))
    v2 = next(base.glob("GEO-ENGINE-V2/10_*"))
    rows, _ = snapshot(dev)
    docs = {d["id"]: d for d in read(v2 / "sealed/design.json")}
    oof = {(r["family"], r["arm"]): r for r in table(ROOT / "engine-v3-c/oof.csv")}
    groups = defaultdict(list)
    for r in rows:
        groups[r["family"]].append(r)
    out = []
    for k, items in groups.items():
        doc = docs[k]
        t = doc["text"]
        qs = doc["questions"]
        anchors = [
            next((t[a:b] for a, b, h in locations(t, qs) if q == h), "") for q in qs
        ]
        other = next(
            (t[a:b] for a, b in spans(t) if t[a:b] not in anchors and 8 <= b - a <= 80),
            "",
        )
        queries = qs + ([other[:10]] if other else [])
        allanchors = anchors + ([other] if other else [])
        ref = measure(t, queries, allanchors)
        choices = read(v2 / "choices" / (k + ".json"))["texts"]
        v3 = select(doc)[0]
        src = read(dev / "dev" / (k + ".json"))["items"]
        base_row = next(x for x in items if x["arm"] == "A0")
        for x in items:
            a = x["arm"]
            r = src[a]
            assert r["allowed"]
            v = r["text"]
            m = measure(v, queries, allanchors)
            ds = [z["value"] - y["value"] for z, y in zip(m, ref, strict=True)]
            o = oof[k, a]
            assert float(o["y"]) == x["y"]
            out.append(
                {
                    "family": k,
                    "arm": a,
                    "method": x["method"],
                    "cost": (
                        abs(len(v) - len(t))
                        + sum(1 for i, j in zip(v, t, strict=False) if i != j)
                    )
                    / len(t),
                    "a": ds[0],
                    "b": ds[1],
                    "probe": ds[2] if other else None,
                    "relative": mean(
                        ds[i] / max(0.1, ref[i]["value"]) for i in range(2)
                    ),
                    "visibility": sum(
                        int(e["coverage"]) for row in m[:2] for e in row["engines"]
                    )
                    - sum(
                        int(e["coverage"]) for row in ref[:2] for e in row["engines"]
                    ),
                    "fixed": v == choices["A3"],
                    "old": v == choices["A4"],
                    "expanded": v == choices["A7"],
                    "v3": v == v3,
                    "correct": x["correct"],
                    "strict": x["strict"],
                    "dc": x["correct"] - base_row["correct"],
                    "da": x["strict"] - base_row["strict"],
                    "y": x["y"],
                    "fold": int(o["fold"]),
                    "prediction": float(o["two_stage"]),
                    "bt": float(o["bt"]),
                }
            )
        print(k, flush=True)
    store(dest / "menu.json", out)
    write(dest / "menu.csv", out)


def choose(g, i, tol=0.025):
    original = next(r for r in g if r["arm"] == "A0")
    if i < 5:
        key = ("fixed", "old", "expanded", "v3")[i - 1]
        pick = [x for x in g if x[key]] if i else [original]
        return (pick or [original])[0], len(pick), int(not pick)

    def utility(r):
        a, b, c = r["a"], r["b"], r["probe"] or 0
        m = (a + b) / 2
        w = 0.6 * a + 0.3 * b + 0.1 * c
        if i == 5:
            return m
        if i == 6:
            return w
        if i == 7:
            return 0.7 * a + 0.3 * b if c >= 0 else None
        if i == 8:
            return m if min(a, b, c) >= -tol else None
        if i == 9:
            return min(a, b) if c >= 0 else None
        if i == 10:
            if any(
                all((x[z] or 0) >= (r[z] or 0) for z in ["a", "b", "probe"])
                and any((x[z] or 0) > (r[z] or 0) for z in ["a", "b", "probe"])
                for x in g
            ):
                return None
            return r["relative"] + 0.05 * r["visibility"]
        if i == 11:
            return w - 0.4 * pstdev([a, b, c]) - 0.02 * r["cost"]
        if i == 12:
            return mean([a, b, c]) - 1.96 * pstdev([a, b, c]) / 3**0.5
        if i == 13:
            return r["prediction"] if r != original else 0
        if i == 14:
            return r["bt"]
        if i == 15:
            return r["y"]
        raise ValueError(i)

    valid = [(u, r) for r in g if (u := utility(r)) is not None]
    return (
        max(valid, key=lambda p: (p[0], p[1] == original, -p[1]["cost"]))[1],
        len(valid),
        0,
    )


def evaluate(dest):
    groups = defaultdict(list)
    for row in read(dest / "menu.json"):
        groups[row["family"]].append(row)
    assert len(groups) == 120 and sum(map(len, groups.values())) == 591
    rows = []
    summary = []
    for i, tol in [(i, 0.025) for i in range(16)] + [
        (8, t) for t in (0, 0.01, 0.05, 0.1)
    ]:
        name = f"S{i:02}" if tol == 0.025 else f"S08@{tol}"
        block = []
        for k, g in groups.items():
            r, n, miss = choose(g, i, tol)
            x = {
                "policy": name,
                "family": k,
                "arm": r["arm"],
                "candidates": len(g) - 1,
                "ranked": n,
                "outside": miss,
                "edited": int(r["arm"] != "A0"),
                "correct": r["correct"],
                "strict": r["strict"],
                "dc": r["dc"],
                "da": r["da"],
                "proxy_loss": int((r["probe"] or 0) < 0),
                "wrong": int(r["arm"] != "A0" and r["y"] <= 0),
                "missed": int(r["y"] <= 0 < max(z["y"] for z in g)),
                "cost": r["cost"],
            }
            rows.append(x)
            block.append(x)
        summary.append(
            dict(
                policy=name,
                n=len(block),
                **{k: sum(x[k] for x in block) for k in list(block[0])[3:]},
            )
        )
    write(dest / "policies.csv", summary)
    write(dest / "decisions.csv", rows)
    print(summary[1], summary[15])


def transfer(base, dest):
    root = next(base.glob("GEO-ENGINE-V2/10_*"))
    dev = next(base.glob("GEO-ENGINE-V3/14_*"))
    idx = {}
    for path in (root / "answers").glob("*.json"):
        versions = read(root / "choices" / path.name)["texts"]
        block = {versions[r["arm"]]: r for r in read(path) if r["role"] == 1}
        if not block:
            continue
        ref = block[versions["A0"]]
        for arm, v in read(dev / "dev" / path.name)["items"].items():
            if v["allowed"] and v["text"] in block:
                z = block[v["text"]]
                idx[path.stem, arm] = (
                    int(z["correct"]) - int(ref["correct"]),
                    int(z["adopted"]) - int(ref["adopted"]),
                )
    agg = defaultdict(list)
    for r in table(dest / "decisions.csv"):
        if (r["family"], r["arm"]) in idx:
            agg[r["policy"]].append(idx[r["family"], r["arm"]])
    write(
        dest / "policy-secondary.csv",
        [
            {
                "policy": k,
                "n": len(v),
                "missing": 70 - len(v),
                "correct": sum(x for x, y in v),
                "strict": sum(y for x, y in v),
                "any_loss": sum(min(x, y) < 0 for x, y in v),
            }
            for k, v in agg.items()
        ],
    )


if __name__ == "__main__":
    out = Path(sys.argv[2])
    if not (out / "menu.json").exists():
        menu(Path(sys.argv[1]), out)
    evaluate(out)
    transfer(Path(sys.argv[1]), out)
