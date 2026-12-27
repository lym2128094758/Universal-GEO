"""Anonymous release and standalone paired analysis. Hidden questions never in the export."""

import argparse
from collections import defaultdict
from pathlib import Path
from statistics import mean

from scripts.core002_stats import load, write
from scripts.engine_trial import BASE
from scripts.rd2_audit225 import read
from scripts.rd3_runner import freeze
from scripts.rd4_audit402 import holm
from scripts.rd4_matrix421 import metrics


def export(root, folder):
    docs = read(root / "experiment/data/design.json")
    choices = read(root / "decisions.json")
    g = root / "experiment"
    ids = {}
    rows = []
    candidates = []
    selection = []
    for i, d in enumerate(docs):
        k = d["id"]
        name = k + ".json"
        pool = read(g / "pool" / name)["pool"]
        selection.append(
            dict(
                family=k,
                panel=int(d["panel"]),
                vector=int(d["vector"]),
                sector=d["sector"],
                length=len(d["text"]),
                **choices[k],
            )
        )
        aliases = {}
        for arm, z in pool.items():
            candidates.append(
                {
                    "family": k,
                    "arm": arm,
                    "body": aliases.setdefault(z["sha"], len(aliases)),
                    "safe": int(z["safety"] == "PASS" and z["wp13"] == "PASS"),
                    "gate": z["safety"],
                    "wp13": z["wp13"],
                    "changed": int(z["changed"]),
                    "eligible": int(
                        z["executable"] and z["changed"] and z["safety"] == "PASS"
                    ),
                    "ranked": int(z["ranked"]),
                    "cost": z["cost"],
                    "pred": mean(z["delta"]),
                }
            )
        for m in ["qwen25_15b", "qwen3_8b"] if i < 2 else ["qwen25_15b"]:
            for z in read(g / m / name):
                row = {
                    j: z[j]
                    for j in (
                        "family",
                        "batch",
                        "role",
                        "arm",
                        "engine",
                        "chunker",
                        "budget",
                        "used",
                        "length",
                        "hit",
                        "conditional",
                        "answer_visible",
                    )
                }
                row["model"] = m
                row["request"] = (
                    ids.setdefault(z["request"], len(ids) + 1)
                    if z.get("request")
                    else None
                )
                for j in (
                    "correct",
                    "adopted",
                    "fact",
                    "exact",
                    "supported",
                    "parsed",
                    "abstain",
                    "scope",
                    "claim_unverified",
                    "cached",
                ):
                    row[j] = int(z[j]) if z.get(j) is not None else None
                rows.append(row)
    write(folder / "observations.csv", rows)
    write(folder / "candidates.csv", candidates)
    write(folder / "decisions.csv", selection)


def analyze(folder):
    docs = {x["family"]: x for x in load(folder / "decisions.csv")}
    obs = load(folder / "observations.csv")
    gates = {(x["family"], x["arm"]): x for x in load(folder / "candidates.csv")}
    main = {
        (x["family"], x["arm"]): x
        for x in obs
        if x["batch"] == "primary" and x["role"] == "hidden0"
    }
    scalar = ("correct", "adopted")

    def choose(f, k):
        if k in ("raw_oracle", "safe_oracle", "executable_oracle"):
            if docs[f]["panel"] != "1":
                raise ValueError("partial pool")
            arms = [
                a
                for g, a in main
                if g == f
                and a != "A13"
                and (
                    a == "A0"
                    or k == "raw_oracle"
                    or gates[g, a]["safe" if k == "safe_oracle" else "eligible"] == "1"
                )
            ]

            def order(a):
                return (
                    -sum(int(main[f, a][m]) for m in scalar),
                    a != "A0",
                    float(gates[f, a]["cost"]),
                    a,
                )

            return min(arms, key=order), len({gates[f, a]["body"] for a in arms})
        a = docs[f].get(k, k)
        return ("A0" if a != "A0" and gates[f, a]["eligible"] != "1" else a), 1

    results = []
    for f in docs:
        if any((f, k) not in main or main[f, k]["correct"] == "" for k in BASE):
            raise ValueError("missing arms")
        for k in (
            *BASE,
            "model",
            "random",
            "rule",
            *(
                ("raw_oracle", "safe_oracle", "executable_oracle")
                if docs[f]["panel"] == "1"
                else ()
            ),
        ):
            a, n = choose(f, k)
            z = main[f, a]
            results.append(
                {
                    "family": f,
                    "method": k,
                    "arm": a,
                    "distinct": n,
                    "correct": int(z["correct"]),
                    "adopted": int(z["adopted"]),
                    "parsed": int(z["parsed"]),
                    "hit": int(z["hit"]),
                    "change": int(a != "A0"),
                }
            )
    write(folder / "paired.csv", results)
    idx = {(z["family"], z["method"]): z for z in results}
    primary = []
    for k in ("A0", "A3"):
        for endpoint in scalar:
            differences = [idx[f, "A13"][endpoint] - idx[f, k][endpoint] for f in docs]
            valid = [
                diff
                for f, diff in zip(docs, differences, strict=True)
                if idx[f, "A13"]["parsed"] and idx[f, k]["parsed"]
            ]
            primary.append(
                dict(
                    base=k,
                    metric=endpoint,
                    paired_valid=len(valid),
                    valid_mean=mean(valid) if valid else None,
                    **metrics(differences),
                )
            )
    holm(primary)

    def group(rows, keys, path):
        groups = defaultdict(list)
        for r in rows:
            groups[tuple(r[k] for k in keys)].append(r)
        out = []
        for key, items in groups.items():
            a = dict(zip(keys, key, strict=True))
            a.update(
                n=len(items),
                families=len({x["family"] for x in items}),
                generated=sum(x["correct"] != "" for x in items),
            )
            for m in ("correct", "adopted", "parsed", "hit", "change", "distinct"):
                if m in items[0]:
                    a[m] = sum(int(x[m] or 0) for x in items)
            out.append(a)
        write(folder / path, out)

    group(results, ["method"], "policy.csv")
    group(
        [x for x in results if docs[x["family"]]["panel"] == "1"],
        ["method"],
        "panel.csv",
    )
    group(
        [
            z | {"split": k, "band": docs[z["family"]][k]}
            for z in results
            if z["method"] in BASE
            for k in ("sector", "difficulty")
        ],
        ["split", "band", "method"],
        "strata.csv",
    )
    group(
        [z for z in obs if z["batch"] != "primary" or z["arm"] in BASE],
        ["batch", "role", "arm", "engine", "budget", "chunker", "model"],
        "contrasts.csv",
    )
    other = {
        (z["family"], z["arm"]): z
        for z in obs
        if z["batch"] == "primary" and z["role"] == "hidden1"
    }
    target = {(z["family"], z["arm"]): z for z in obs if z["batch"] == "transfer"}
    transfer = []
    for f in docs:
        for k in BASE:
            a, _ = choose(f, k)
            for metric in scalar:
                h = idx[f, k][metric] - idx[f, "A0"][metric]

                def diff(x, f=f, a=a, metric=metric):
                    return (
                        int(x[f, a][metric]) - int(x[f, "A0"][metric])
                        if (f, a) in x
                        else None
                    )

                transfer.append(
                    {
                        "family": f,
                        "method": k,
                        "metric": metric,
                        "target": diff(target),
                        "hidden": h,
                        "other": diff(other),
                    }
                )
    write(folder / "transfer.csv", transfer)
    stats = {
        "families": len(docs),
        "rows": len(obs),
        "assigned": sum(bool(x["request"]) for x in obs),
        "requests": len({x["request"] for x in obs if x["request"]}),
        "primary": primary,
    }
    freeze(folder, {"summary.json": stats})
    return stats


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("--private-root", type=Path)
    a = p.parse_args()
    if a.private_root:
        export(a.private_root, a.folder)
    print(analyze(a.folder))
