import sys
from collections import Counter
from pathlib import Path

from geo.studio.fix001_select import LABELS, select
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read


def main(p, out):
    rows = []
    n = Counter()
    for f in sorted(p.glob("*.json")):
        z = read(f)
        choices, pred = select(z)
        assert tuple(choices) == LABELS
        byid = {r["id"]: r for r in z["candidates"]}
        for key, x in choices.items():
            r = byid[x]
            assert r["eligible"] and r["qualification"]["level"] >= 3
            rows.append(
                {
                    "family": f.stem,
                    "selector": key,
                    "id": x,
                    "operation": r["operation"],
                    "mean": r["expected"],
                    "worst": min(r["scores"]),
                    "changed": int(x != "noop"),
                    "substantive": int(r["substantive"]),
                    "supported": sum(a["state"] == "SHADOW" for a in pred.values()),
                }
            )
            n[key] += int(x != "noop")
        for r in byid.values():
            if r["eligible"] and r["id"] != "noop":
                n["eligible"] += 1
                n["excluded"] += int(min(r["scores"]) < 0)
                n["positive_loss"] += int(min(r["scores"]) < 0 < r["expected"])
                n["scored"] += int(pred.get(r["id"], {}).get("state") == "SHADOW")
    write(out / "fix07-development.csv", rows)
    print(len(rows), n)


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
