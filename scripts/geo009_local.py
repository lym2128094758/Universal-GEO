"""Authorized local repeat of plans, diagnostics and scores. No inference."""

import csv
import os
from collections import Counter
from pathlib import Path

from scripts import geo009_run as run
from scripts import geo009_score as score
from scripts.geo009_pairs import need, project


def audit(write=False):
    work = Path(os.environ["GEO009_WORK"])
    panel = Path(os.environ["GEO009_PANEL"])
    phases = ("pilot", "main", "screen")
    for phase in phases:
        for suffix in ("plan", "jobs"):
            need(
                (work / f"{phase}-{suffix}.json").is_file(), "missing original snapshot"
            )
        run.prepare(panel, work, phase)
    docs = {x["id"]: x for x in score.verify_inputs(panel)}
    counts = Counter()
    for phase in phases:
        for r in run.read(work / (phase + "-plan.json")):
            d = docs[r["family"]]
            s = d["text"]
            h = r["offers"]["H"]["body"]
            if h:
                counts["heading_inverse"] += int(h.partition("\n")[2] == s)
                counts["heading_unbound"] += int(
                    not run.gen.BIND.match(s[run.gen.SUBJECT.match(s).end() :])
                )
            t = r["offers"]["F"]["body"]
            if not t:
                continue
            q = d["questions"][0]
            item = run.arms(s, [q])[1]["E06"]
            need(item["text"] == t, "E06 mismatch")
            counts["legacy_" + item["status"]] += 1
            found = next(
                (
                    e
                    for e in run.old.preview(
                        s, [q], article_id=run.old.digest(s), as_of="2026-12-29"
                    )["candidates"]
                    if e["id"] == "E06"
                ),
                None,
            )
            if found:
                counts["found"] += 1
                counts["same"] += int(found["text"] == t)
                counts["eligible"] += int(found["eligible"])
                counts["wp13"] += int(found["wp13"])
                counts["gate_pass"] += int(found["gate"] == "PASS")
                counts["recommend"] += int(found["qualification"]["recommend"])
                counts["auto_pass"] += int(found["proof"]["state"] == "AUTO_PASS")
    with (work / "resources.csv").open(encoding="utf-8-sig") as f:
        samples = [list(map(int, r[1:])) for r in csv.reader(f)]
    stats = {
        "checks": dict(counts),
        "samples": len(samples),
        "minimum_free_bytes": [min(x[i] for x in samples) for i in (0, 1)],
        "gpu_peak_mib": max(x[2] for x in samples),
        "gpu_min_free_mib": min(x[3] for x in samples),
        "batches": {},
    }
    for phase in ("pilot", "resource", "continuation"):
        r = run.read(work / (phase + "-done.json"))
        stats["batches"][phase] = {n: r[n] for n in ("seen", "complete", "seconds")}
    print(stats, flush=True)
    project("resources.json", stats, write)
    original = score.write
    try:
        score.write = lambda name, entries: project(name, entries, False)
        score.export()
    finally:
        score.write = original


if __name__ == "__main__":
    audit()
