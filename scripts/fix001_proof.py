"""Re-evaluate the V3 history on a single policy, independent of stored approval flags."""

import csv
import json
import sys
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.studio.engine_v3_guard import render
from geo.studio.engine_v3_lab import locations, proposals
from geo.studio.fix001_eligibility import Scope
from geo.studio.fix001_proof import inspect
from scripts.engine_v2_width import write


def audit(folder, out):
    history = Path("research/review/engine-v4/oava-conflicts.csv")
    with history.open(encoding="utf-8-sig") as f:
        frozen = {(r["family"], int(r["idx"])): r for r in csv.DictReader(f)}
    rows = []
    for p in sorted((folder / "records").glob("*.json")):
        rec = json.loads(p.read_text(encoding="utf8"))
        d = rec["design"]
        t, qs = d["text"], d["questions"]
        scope = Scope(fingerprint(t), True, True, True)
        loc = locations(t, qs)
        anchors = [next((t[a:b] for a, b, z in loc if z == q), "") for q in qs]
        seen = {t}
        if not rec["rows"]:
            continue
        for op, rs, q in proposals(t, qs, list(range(1, 16))):
            v = render(t, op, rs, q)
            if v in seen:
                continue
            idx = len(seen) - 1
            seen.add(v)
            assert rec["rows"][idx]["text"] == v
            before = frozen[d["id"], idx]
            x = inspect(t, qs, op, rs, [q] if q else [], v, scope, anchors=anchors)
            y = x["qualification"]
            rows.append(
                {
                    "family": d["id"],
                    "idx": idx,
                    "op": op,
                    "old_proof": int(before["oava"] == "AUTO_PASS"),
                    "route": x["proof"]["route"],
                    "wp": int(x["wp13"]),
                    "gate": x["gate"],
                    "proof": x["proof"]["state"],
                    "level": y["level"],
                    "reasons": "|".join(s for z in y["failures"].values() for s in z),
                    "production": int(y["save"]),
                }
            )
        assert len(rec["rows"]) == len(seen) - 1
    assert len(rows) == 2253 and sum(r["old_proof"] for r in rows) == 643
    write(out / "fix03-replay.csv", rows)
    for z in (rows, [r for r in rows if r["old_proof"]]):
        print(
            len(z),
            Counter(r["level"] for r in z),
            Counter(r["op"] for r in z if r["level"] >= 3),
        )


if __name__ == "__main__":
    audit(*map(Path, sys.argv[1:]))
