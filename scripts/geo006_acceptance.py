"""Publish only opaque test ordinals and aggregate host samples, never raw logs."""

import csv
import sys
from collections import Counter
from datetime import datetime
from itertools import pairwise
from pathlib import Path

from scripts.geo001_acceptance import suite
from scripts.geo001_recount import read, require, rows, write
from scripts.geo006_audit import EXT
from scripts.run_geo001_round1 import save


def resources(path):
    with path.open(encoding="utf-8-sig") as f:
        data = [
            (datetime.fromisoformat(t), int(d), int(e), int(gpu))
            for t, d, e, gpu in csv.reader(f)
        ]
    gaps = [(y[0] - x[0]).total_seconds() for x, y in pairwise(data)]
    require(
        len(data) > 2 and min(gaps) > 0 and min(min(x[1:3]) for x in data) > 5 * 2**30,
        "invalid samples",
    )
    report = {
        "samples": len(data),
        "seconds": round((data[-1][0] - data[0][0]).total_seconds(), 3),
        "max_interval_seconds": round(max(gaps), 3),
    }
    for i, key in enumerate(("project_bytes", "workspace_bytes", "gpu_used_mib"), 1):
        values = [x[i] for x in data]
        report[key] = {
            "start": values[0],
            "end": values[-1],
            "min": min(values),
            "max": max(values),
        }
    return report


def project(now, prior):
    old = (
        suite(prior / "baseline.xml")[0].keys() | suite(prior / "special.xml")[0].keys()
    )
    require(len(old) == 2431, "prior coverage")
    results = []
    report = {}
    seen = set()
    for name in ("regression", "review", "new"):
        cases, elapsed = suite(
            now / ("new-final.xml" if name == "new" else name + ".xml")
        )
        require(not seen.intersection(cases), "duplicate test")
        seen.update(cases)
        if name == "review":
            require(seen == old, "baseline identities differ")
        report[name] = {
            "passed": len(cases),
            "seconds": elapsed,
            "skipped": 0,
            "failures": 0,
            "errors": 0,
        }
        for i, ((module, _), ms) in enumerate(sorted(cases.items()), 1):
            results.append(
                {
                    "run": name,
                    "ordinal": i,
                    "layer": next(
                        (s for s in ("integration", "unit") if s in module.split(".")),
                        "other",
                    ),
                    "result": "PASS",
                    "ms": ms,
                }
            )
    report.update(
        previous=len(old),
        missing=len(old - seen),
        distinct=len(seen),
        layers=Counter(x["layer"] for x in results),
        sampled=resources(now / "resources.csv"),
    )
    write(EXT / "test_cases.csv", results)
    save(EXT / "tests.json", report)


def verify():
    cases = rows(EXT / "test_cases.csv")
    report = read(EXT / "tests.json")
    require(
        len(cases)
        == len({(x["run"], x["ordinal"]) for x in cases})
        == report["distinct"],
        "test count",
    )
    require(
        report["previous"]
        == report["regression"]["passed"] + report["review"]["passed"]
        == 2431
        and report["missing"] == 0,
        "coverage",
    )
    require(Counter(x["layer"] for x in cases) == report["layers"], "test layers")
    require(all(x["result"] == "PASS" and int(x["ms"]) >= 0 for x in cases), "status")
    for n in ("regression", "review", "new"):
        require(
            [int(x["ordinal"]) for x in cases if x["run"] == n]
            == list(range(1, 1 + report[n]["passed"]))
            and not any(report[n][s] for s in ("skipped", "failures", "errors")),
            "run",
        )
    print(report)


if __name__ == "__main__":
    if len(sys.argv) > 1:
        project(*map(Path, sys.argv[1:]))
    verify()
