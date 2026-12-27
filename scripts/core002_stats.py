"""Recompute anonymized family endpoints from sealed receipts or the public CSV."""

import argparse
import csv
import json
from collections import defaultdict
from pathlib import Path
from statistics import mean

from scripts.core002_pool import POLICIES
from scripts.core002_trial import MAIN
from scripts.rd2_audit225 import read
from scripts.rd4_audit402 import holm
from scripts.rd4_matrix421 import metrics


def write(f, rows):
    if not rows:
        raise ValueError("empty table")
    f.parent.mkdir(exist_ok=True, parents=True)
    with f.open("w", encoding="utf8", newline="") as stream:
        w = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(rows)


def load(f):
    with f.open(encoding="utf8") as stream:
        return list(csv.DictReader(stream))


def release(root, folder):
    rows = []
    choices = []
    candidates = []
    ids = {}
    docs = read(root / "data/design.json")
    for j, doc in enumerate(docs):
        name = doc["id"] + ".json"
        family = f"F{j + 1:03}"
        data = read(root / "pool" / name)
        pool = data["pool"]
        gen = read(root / "generation" / name)
        choices.append(
            dict(
                family=family,
                panel=int(doc["panel"]),
                vector=int(doc["vector"]),
                sector=doc["sector"],
                length=len(doc["text"]),
                plan=gen["status"],
                operation=gen.get("plan", {}).get("operation"),
                **data["choices"],
            )
        )
        dedup = {}
        for k, v in pool.items():
            candidates.append(
                {
                    "family": family,
                    "arm": k,
                    "source": v["source"],
                    "body": dedup.setdefault(v["sha"], len(dedup)),
                    "operation": v["operation"],
                    "changed": int(v["changed"]),
                    "substantive": int(v["substantive"]),
                    "fallback": int(v["fallback"]),
                    "applicable": int(v["applicable"]),
                    "wp13": v["wp13"],
                    "gate": v["safety"],
                    "reason": v["reason"]
                    if v["reason"].isupper() and len(v["reason"]) < 64
                    else "OTHER",
                    "ranked": int(v["ranked"]),
                    "executable": int(v["executable"]),
                    "saved": 0,
                    "edit_share": round(v["cost"], 6),
                    "model_slot": v["calls"],
                    "predicted": round(mean(v["delta"]), 6),
                }
            )
        for phase in ["trial", "vector"] if doc["vector"] else ["trial"]:
            for z in read(root / phase / name):
                item = {
                    k: z[k]
                    for k in (
                        "batch",
                        "role",
                        "arm",
                        "engine",
                        "budget",
                        "chunker",
                        "used",
                        "length",
                        "change",
                        "hit",
                        "context",
                        "conditional",
                        "joint",
                    )
                }
                g = z.get("result")
                item.update(
                    request=ids.setdefault(z["request"], len(ids) + 1) if g else None,
                    cached=int(z["cached"]) if g else None,
                )
                for k in (
                    "parsed",
                    "correct",
                    "adopted",
                    "claim_unverified",
                    "supported",
                    "exact",
                    "fact",
                    "scope",
                    "abstain",
                ):
                    item[k] = int(g[k]) if g and g[k] is not None else None
                rows.append({"family": family, "sector": doc["sector"], **item})
    write(folder / "outcomes.csv", rows)
    write(folder / "policies.csv", choices)
    write(folder / "candidates.csv", candidates)
    write(folder / "safety.csv", read(root / "safety.json"))
    return len(rows), len(ids)


def analyze(folder):
    rows = load(folder / "outcomes.csv")
    meta = {x["family"]: x for x in load(folder / "policies.csv")}
    pool = {(x["family"], x["arm"]): x for x in load(folder / "candidates.csv")}
    primary = {
        (r["family"], r["arm"]): r
        for r in rows
        if r["batch"] == "primary" and r["role"] == "hidden0" and r["correct"] != ""
    }
    if len(meta) != 132 or any((k, a) not in primary for k in meta for a in MAIN):
        raise ValueError("incomplete pairs")

    def score(f, a, m):
        r = primary[f, a]
        return (
            int(r[m]) if m != "joint_score" else int(r["correct"]) + int(r["adopted"])
        )

    stats = []
    for base in ("A0", "A2", "A3", "A5"):
        for m in ("correct", "adopted"):
            left = sum(score(f, base, m) for f in meta)
            right = sum(score(f, "A13", m) for f in meta)
            delta = metrics([score(f, "A13", m) - score(f, base, m) for f in meta])
            stats.append(
                dict(
                    arm="A13",
                    baseline=base,
                    endpoint=m,
                    original=left,
                    new=right,
                    relative=right / left - 1 if left else None,
                    **delta,
                )
            )
    holm(stats)
    panel = [f for f, x in meta.items() if x["panel"] == "1"]

    def oracle(f, mode):
        keys = [
            a
            for fam, a in primary
            if fam == f
            and a != "A13"
            and (
                a == "A0"
                or mode == "raw"
                or (
                    pool[f, a]["gate"] == "PASS"
                    and pool[f, a]["changed"] == "1"
                    and (mode == "safe" or pool[f, a]["executable"] == "1")
                )
            )
        ]
        return min(
            keys,
            key=lambda a: (
                -score(f, a, "joint_score"),
                a != "A0",
                float(pool[f, a]["edit_share"]),
                a,
            ),
        ), len({pool[f, a]["body"] for a in keys})

    chosen = []
    for f in panel:
        for method in (
            *["A" + str(i) for i in range(14)],
            *POLICIES,
            "random",
            "rule",
            "raw",
            "safe",
            "executable",
            "retained",
        ):
            if method in ("raw", "safe", "executable"):
                a, n = oracle(f, method)
            elif method == "retained":
                a, n = "A0", 1
            else:
                a, n = meta[f].get(method, method), 1
            chosen.append(
                {
                    "family": f,
                    "method": method,
                    "arm": a,
                    "distinct": n,
                    "correct": score(f, a, "correct"),
                    "adopted": score(f, a, "adopted"),
                    "delta": score(f, a, "joint_score") - score(f, "A0", "joint_score"),
                }
            )

    def aggregate(name, source, cols):
        groups = defaultdict(list)
        for z in source:
            groups[tuple(z[k] for k in cols)].append(z)
        ans = []
        for key, vals in groups.items():
            measured = [x for x in vals if x["correct"] != ""]
            r = dict(zip(cols, key, strict=True))
            r.update(
                families=len({v["family"] for v in vals}),
                rows=len(vals),
                answers=len(measured),
                correct=sum(int(x["correct"]) for x in measured),
                adopted=sum(int(x["adopted"]) for x in measured),
            )
            if "hit" in vals[0]:
                r.update(
                    visible=sum(int(x["hit"] or 0) for x in vals),
                    available=sum(x["hit"] != "" for x in vals),
                    edits=sum(int(x["change"]) for x in vals),
                )
            else:
                r.update(
                    win=sum(x["delta"] > 0 for x in vals),
                    loss=sum(x["delta"] < 0 for x in vals),
                    tie=sum(x["delta"] == 0 for x in vals),
                    distinct=sum(x["distinct"] for x in vals),
                )
            ans.append(r)
        write(folder / (name + ".csv"), ans)
        return ans

    write(folder / "oracle_by_family.csv", chosen)
    aggregate("oracle", chosen, ["method"])
    aggregate(
        "ablations", [x for x in rows if x["batch"] == "ablation"], ["role", "arm"]
    )
    aggregate(
        "engines",
        [x for x in rows if x["batch"] in ("engines", "shuffle", "budget")],
        ["batch", "engine", "budget", "chunker", "arm"],
    )
    aggregate("main", [x for x in primary.values() if x["arm"] in MAIN], ["arm"])
    strata = []
    for f, x in meta.items():
        for k, g in (
            ("sector", x["sector"]),
            (
                "length",
                "<500"
                if int(x["length"]) < 500
                else "500-1499"
                if int(x["length"]) < 1500
                else "1500+",
            ),
        ):
            for a in MAIN:
                strata.append(primary[f, a] | {"axis": k, "group": g})
    aggregate("strata", strata, ["axis", "group", "arm"])
    fair = []
    for f in meta:
        for arm in MAIN:
            v = pool[f, arm]
            for method in ("raw", "safe", "executable", "business_retention"):
                allowed = (
                    method == "raw"
                    or method == "safe"
                    and v["gate"] == "PASS"
                    or method == "executable"
                    and v["executable"] == "1"
                )
                a = arm if allowed else "A0"
                fair.append(primary[f, a] | {"policy": method, "method": arm})
    aggregate("fair", fair, ["policy", "method"])
    pairs = {(x["family"], x["arm"]): x for x in rows if x["batch"] == "transfer"}
    transfer = []
    for f in panel:
        for a in MAIN:
            for m in ("correct", "adopted", "hit"):
                t = int(pairs[f, a][m]) - int(pairs[f, "A0"][m])
                other = score(f, a, m) - score(f, "A0", m)
                transfer.append(
                    {
                        "family": f,
                        "arm": a,
                        "endpoint": m,
                        "target": t,
                        "hidden": other,
                        "negative": int(t > 0 > other),
                    }
                )
    write(folder / "transfer.csv", transfer)
    out = {
        "rows": len(rows),
        "inferences": len({z["request"] for z in rows if z["request"]}),
        "assignments": sum(bool(z["request"]) for z in rows),
        "panel": len(panel),
        "main": stats,
    }
    (folder / "stats.json").write_text(
        json.dumps(out, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    return out


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("folder", type=Path)
    p.add_argument("--private-root", type=Path)
    a = p.parse_args()
    if a.private_root:
        print(release(a.private_root, a.folder))
    print(analyze(a.folder))
