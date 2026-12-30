"""Project only validated counts and numeric timings from local acceptance logs."""

import csv
import itertools
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path
from xml.etree import ElementTree

from geo.infrastructure.storage.public_redaction import audit_public_projection
from scripts.geo001_recount import OUT, read, require, write
from scripts.run_geo001_round1 import save


def suite(path):
    tree = ElementTree.parse(path)
    tests = list(tree.iter("testcase"))
    keys = [(x.get("classname"), x.get("name")) for x in tests]
    require(
        tests and len(keys) == len(set(keys)) and all(a and b for a, b in keys),
        "test identities",
    )
    for s in tree.iter("testsuite"):
        require(
            all(s.get(f) == "0" for f in ("skipped", "failures", "errors")),
            "unsuccessful suite",
        )
    require(
        all(
            not list(x.iter("failure"))
            and not list(x.iter("error"))
            and not list(x.iter("skipped"))
            for x in tests
        ),
        "incomplete case",
    )
    return dict(
        zip(keys, [round(1000 * float(x.get("time"))) for x in tests], strict=True)
    ), sum(float(x.get("time")) for x in tree.iter("testsuite"))


def sample(folder):
    def instant(s):
        return datetime.fromisoformat(s.strip()).replace(tzinfo=None)

    start, end = [
        instant((folder / ("retest-" + f)).read_text(encoding="utf-8-sig"))
        for f in ("start", "end")
    ]
    with (folder / "peaks.csv").open(encoding="utf-8-sig") as f:
        seen = [(instant(t), [int(c), int(d), int(e)]) for t, c, d, e in csv.reader(f)]
    first = max(i for i, (t, _) in enumerate(seen) if t <= start)
    last = min(i for i, (t, _) in enumerate(seen) if t >= end)
    window = seen[first : last + 1]
    gap = max((b[0] - a[0]).total_seconds() for a, b in itertools.pairwise(window))
    require(len(window) > 2 and end > start and 0 < gap < 10, "sampling gap")
    disks = {}
    for n, label in enumerate(("system", "project", "workspace")):
        seq = [v[n] for _, v in window]
        require(min(seq) > 5 * 1024**3, "space threshold")
        disks[label] = {
            "start": seq[0],
            "min_free": min(seq),
            "end": seq[-1],
            "max_drawdown_from_start": seq[0] - min(seq),
        }
    return {
        "unit": "bytes",
        "samples": len(window),
        "max_gap_seconds": round(gap, 3),
        "duration_seconds": round((end - start).total_seconds(), 3),
        "drives": disks,
    }


def export(folder, previous):
    original, _ = suite(previous)
    require(len(original) == 2375, "unexpected baseline")
    report = {}
    individual = []
    interrupted = ElementTree.parse(folder / "intermediate-retest.xml")
    tests = list(interrupted.iter("testcase"))
    failed = [x for x in tests if x.find("failure") is not None]
    require(
        len(tests) == len(original)
        and {(x.get("classname"), x.get("name")) for x in tests} == original.keys()
        and len(failed) == 1
        and failed[0].get("name") == "test_independent_evidence"
        and "Stale review" in failed[0].find("failure").get("message", "")
        and not list(interrupted.iter("skipped"))
        and not list(interrupted.iter("error")),
        "intermediate failure",
    )
    report["intermediate"] = {
        "passed": len(tests) - 1,
        "failures": 1,
        "failed_case": "test_independent_evidence",
        "reason": "STALE_REVIEW_MANIFEST",
        "seconds": float(interrupted.find("testsuite").get("time")),
    }
    for i, x in enumerate(tests, 1):
        module = x.get("classname")
        individual.append(
            {
                "run": "intermediate",
                "ordinal": i,
                "layer": "integration"
                if ".integration." in module
                else "unit"
                if ".unit." in module
                else "other",
                "result": "FAIL" if x in failed else "PASS",
                "ms": round(1000 * float(x.get("time"))),
            }
        )
    for name in ("baseline", "retest", "special"):
        cases, duration = suite(folder / (name + ".xml"))
        if name != "special":
            require(original.keys() == cases.keys(), "regression membership drift")
        report[name] = {
            "passed": len(cases),
            "seconds": round(duration, 3),
            "skipped": 0,
            "failures": 0,
            "errors": 0,
            "overlap_previous": len(original.keys() & cases.keys()),
        }
        for i, ((module, _), ms) in enumerate(cases.items(), 1):
            individual.append(
                {
                    "run": name,
                    "ordinal": i,
                    "layer": "integration"
                    if ".integration." in module
                    else "unit"
                    if ".unit." in module
                    else "other",
                    "result": "PASS",
                    "ms": ms,
                }
            )
    report["distinct"] = len(original.keys() | cases.keys())
    report["layers"] = Counter(x["layer"] for x in individual)
    storage = read(folder / "storage.json")
    require(
        set(storage)
        == {
            "categories",
            "input_sha256",
            "prior_validation",
            "recorded_bytes",
            "removed_duplicates_absent",
            "retained_zip_sha256_crc",
            "model_digest_verified",
            "unrecorded_cache_bytes",
        },
        "storage schema",
    )
    require(
        all(storage["prior_validation"].values())
        and storage["model_digest_verified"]
        and storage["removed_duplicates_absent"]
        == storage["retained_zip_sha256_crc"]
        == 44,
        "archive evidence",
    )
    storage["regression"] = sample(folder)
    audit = audit_public_projection(storage)
    require(audit.passed, "sensitive metadata")
    storage["redaction"] = audit.as_dict()
    save(OUT / "test_log.json", report)
    save(OUT / "redaction_acceptance.json", storage)
    write(OUT / "test_cases.csv", individual)
    print(report, storage["regression"])


if __name__ == "__main__":
    export(*map(Path, sys.argv[1:]))
