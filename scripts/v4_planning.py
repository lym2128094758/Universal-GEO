"""Development replay only. Explicit states, cost ledger and independent gate conflicts."""

import sys
from collections import Counter
from pathlib import Path

from geo.studio.engine_v4 import optimize
from geo.studio.engine_v4_decision import decide
from geo.studio.engine_v4_plan import expanded, graph, plans
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read, store


def benchmark(base, out):
    root = next(base.glob("GEO-ENGINE-V3/18_*"))
    docs = read(root / "sealed/design.json")
    counts = Counter()
    rows = []
    objectives = []
    for d in docs:
        topic = d["sector"]
        if counts[topic] >= 4:
            continue
        counts[topic] += 1
        k = d["id"]
        p = out / (k + ".json")
        if not p.exists():
            t = d["text"]
            qs = d["questions"]
            z = expanded(t, qs)
            g = graph(t, qs)
            result = {
                "nodes": g,
                "methods": plans(g),
                "before": optimize(t, qs)["selected_id"],
                "after": z["selected_id"],
                "objectives": decide(z),
            }
            store(p, result)
        data = read(p)
        for name, i in data["methods"].items():
            u = data["nodes"][i]
            rows.append(
                {
                    "family": k,
                    "method": name,
                    "states": len(data["nodes"]),
                    "depth": u["depth"],
                    "gain": u["score"],
                    "worst": u["worst"],
                    "chars": u["cost"],
                    "before": data["before"],
                    "after": data["after"],
                }
            )
        for name, op in data["objectives"]["winners"].items():
            objectives.append(
                dict(family=k, rule=name, op=op, **data["objectives"]["vectors"][op])
            )
        print(k, len(data["nodes"]), data["after"], flush=True)
    write(out / "planners.csv", rows)
    write(out / "objectives.csv", objectives)


if __name__ == "__main__":
    benchmark(*map(Path, sys.argv[1:]))
