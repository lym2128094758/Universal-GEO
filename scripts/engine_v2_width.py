"""Independent candidate counts and operation funnel, no hidden answers."""

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path

from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash


def write(path, data):
    with path.open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(data)


def report(root, dest):
    dest.mkdir(exist_ok=True, parents=True)
    protocol = read(root / "protocol-v2-r1.json")
    docs = read(root / "sealed/design.json") + read(
        next(root.parents[1].glob("GEO-ENGINE-V1/03*/sealed/design.json"))
    )
    lock = read(root / "pools-lock.json")
    rows = []
    counts = defaultdict(Counter)
    allrows = []
    for d in docs:
        k = d["id"]
        group = protocol["split"].get(k, "replay")
        f = root / "pool1" / (k + ".json")
        if file_hash(f) != lock[k]:
            raise ValueError("unbound pool")
        z = read(f)
        ops = z["options"]
        names = [a for a in ops if a != "A0"]
        assert len({o["text"] for o in ops.values()}) == len(ops)
        ranked = [a for a in names if ops[a]["ranked"]]
        assert all(ops[a]["wp"] == ops[a]["gate"] == "PASS" for a in ranked)
        for a in names:
            o = ops[a]
            v = o["text"]
            duplicated = any(
                v.count(q) > max(1, d["text"].count(q)) for q in d["questions"]
            )
            c = counts[group, o["operation"]]
            c.update(
                generated=1,
                safe=int(o["wp"] == o["gate"] == "PASS"),
                ranked=int(a in ranked),
                selected=int(a == z["new"]),
            )
            allrows.append(
                {
                    "family": k,
                    "arm": a,
                    "op": o["operation"],
                    "gate": o["gate"],
                    "wp13": o["wp"],
                    "ranked": int(a in ranked),
                    "chosen": int(a == z["new"]),
                    "duplicate": int(duplicated),
                    "cost": o["cost"],
                }
            )
        rows.append(
            {
                "family": k,
                "split": group,
                "sector": d["sector"],
                "opportunity": int(any(z["diagnosis"]["query_spans"])),
                "generated": len(names),
                "safe": sum(ops[a]["wp"] == ops[a]["gate"] == "PASS" for a in names),
                "old": sum(a in ranked for a in ["A3", "A6"]),
                "width": len(ranked),
                "selected": int(z["new"] != "A0"),
                "distinct_operations": len({ops[a]["operation"] for a in ranked}),
                "multi_slot": int("two_slots" in ranked),
            }
        )
    write(dest / "width.csv", rows)
    write(dest / "candidates.csv", allrows)
    matrix = []
    defs = {
        x["operation_id"]: x
        for x in read(Path("configs/operations/operations_v1.json"))
    }
    cards = {
        p.stem: read(p) for p in Path("configs/strategies").glob("STR_CORE_*.json")
    }
    assert len(defs) == 62 and len(cards) == 18
    write(
        dest / "contracts.csv",
        [
            {
                **d,
                "conditions": cards[d["parent_strategy_id"]]["definition"][
                    "conditions"
                ],
                "relations": cards[d["parent_strategy_id"]]["definition"][
                    "graph_relations"
                ],
                "prohibited": cards[d["parent_strategy_id"]]["metadata"][
                    "prohibited_edits"
                ],
                "lifecycle": "RESEARCH_ONLY, production unchanged",
            }
            for d in defs.values()
        ],
    )
    with open("research/review/core002/operations.csv", encoding="utf-8-sig") as f:
        for r in csv.DictReader(f):
            for group in ["replay", "calibration", "test"]:
                c = counts[group, r["operation"]]
                matrix.append(
                    r
                    | {
                        "v2_split": group,
                        **{
                            "v2_" + a: c[a]
                            for a in ["generated", "safe", "ranked", "selected"]
                        },
                        "v2_saved": 0,
                        "v2_actual_gain": "UNKNOWN",
                    }
                )
    write(dest / "operations.csv", matrix)
    summary = []
    for g in ["replay", "calibration", "test"]:
        for sector in ["ALL", *sorted({r["sector"] for r in rows if r["split"] == g})]:
            sub = [
                r for r in rows if r["split"] == g and sector in ("ALL", r["sector"])
            ]
            summary.append(
                {
                    "group": g,
                    "sector": sector,
                    "n": len(sub),
                    "mean_width": sum(r["width"] for r in sub) / len(sub),
                    **{
                        k: sum(bool(r[k]) for r in sub)
                        for k in (
                            "opportunity",
                            "generated",
                            "safe",
                            "width",
                            "selected",
                            "multi_slot",
                        )
                    },
                    **{
                        k + str(i): sum(min(3, r[k]) == i for r in sub)
                        for i in range(4)
                        for k in ["old", "width"]
                    },
                }
            )
    write(dest / "strata.csv", summary)
    for r in summary:
        if r["sector"] == "ALL":
            print(r)


if __name__ == "__main__":
    report(*map(Path, sys.argv[1:]))
