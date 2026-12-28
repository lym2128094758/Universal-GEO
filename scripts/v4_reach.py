"""Count observed contract stages. A parent link never dispatches a production primitive."""

import sys
from collections import Counter
from pathlib import Path

from geo.studio.engine_v3_lab import registry
from geo.studio.engine_v4 import CARDS
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash


def reach(p, out):
    counts = {op: Counter() for op in [*CARDS, "noop"]}
    blockers = Counter()
    for k, h in read(p / "selection-lock.json").items():
        path = p / "chosen" / (k + ".json")
        assert file_hash(path) == h
        z = read(path)["preview"]
        for r in z["candidates"]:
            op = r["id"]
            if op == "E06":
                blockers.update(r["proof"]["reasons"])
            c = counts[op]
            for name, flag in {
                "recalled": True,
                "executed": r["text"] != z["original"] or op == "noop",
                "verified": r["proof"]["state"]
                in ("HARD_BLOCK", "REVIEW_REQUIRED", "AUTO_PASS"),
                "proved": r["proof"]["state"] == "AUTO_PASS",
                "wp13": r["wp13"],
                "rankable": r["eligible"],
                "selectable": r["eligible"] and min(r["scores"]) >= 0,
                "selected": z["selected_id"] == op,
                "retained": False,
            }.items():
                c[name] += int(flag)
    rows = [
        dict(
            operation=op,
            parent=CARDS.get(op, (18,))[0],
            defined=1,
            implemented=1,
            **dict.fromkeys(
                [
                    "recalled",
                    "executed",
                    "verified",
                    "proved",
                    "wp13",
                    "rankable",
                    "selectable",
                    "selected",
                    "retained",
                ],
                0,
            ),
        )
        | c
        for op, c in counts.items()
    ]
    write(out / "editor.csv", rows)
    write(
        out / "qa-review.csv",
        [{"reason": k, "n": n} for k, n in blockers.most_common()],
    )
    cards, _ = registry()
    parents = []
    atoms = []
    for i, c in cards.items():
        ops = [r for r in rows if r["parent"] == i]
        parents.append(
            dict(
                parent=i,
                name=c["name"],
                defined=1,
                editor_routes=len(ops),
                **{
                    m: sum(r[m] for r in ops)
                    for m in (
                        "recalled",
                        "executed",
                        "verified",
                        "rankable",
                        "selectable",
                        "selected",
                        "retained",
                    )
                },
            )
        )
        for a in c["atoms"]:
            atoms.append(
                {
                    "parent": i,
                    "operation": a["operation_id"],
                    "name": a["name"],
                    "version": a.get("version", "1.0.0"),
                    "defined": 1,
                    "registry_linked": 1,
                    "preview_parent": ",".join(r["operation"] for r in ops),
                    "production_dispatches": 0,
                }
            )
    write(out / "parents.csv", parents)
    write(out / "atoms.csv", atoms)


if __name__ == "__main__":
    reach(*map(Path, sys.argv[1:]))
