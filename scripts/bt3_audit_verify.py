"""Recount the public BT002 operation audit without article text or engine imports."""

import csv
import json
import sys
from collections import Counter
from pathlib import Path


def read(folder, name):
    with (folder / name).open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def recount(folder):
    evidence = read(folder, "audit-attempts.csv")
    families = read(folder, "audit-families.csv")
    groups = {f["family"]: f for f in families}
    if len(groups) != len(families) or {r["family"] for r in evidence} != groups.keys():
        raise ValueError("family mismatch")
    singles = [x for x in evidence if x["operation"].startswith("bt2-C")]
    if singles != read(folder, "audit-321.csv"):
        raise ValueError("operation subset mismatch")
    for family, meta in groups.items():
        rows = [r for r in evidence if r["family"] == family]
        if [int(x["position"]) for x in rows] != list(
            range(1, int(meta["attempted"]) + 1)
        ):
            raise ValueError("incomplete attempts")
        if sum(int(r["retained"]) for r in rows) != int(meta["retained_components"]):
            raise ValueError("retention mismatch")
        if int(meta["attempted"]) + int(meta["slice_loss"]) != int(meta["planned"]):
            raise ValueError("schedule mismatch")
    for row in singles:
        missing = "DISPLAY_OR_DUPLICATION_UNPROVEN" in row["reasons"].split("|")
        if int(row["default_branch"]) != missing or missing != (
            row["operation_proof"] == "NO_CHECK"
        ):
            raise ValueError("default branch mismatch")
        if int(row["rankable"]) or int(row["level"]) >= 3:
            raise ValueError("unexpected admission")
    report = {
        "families": len(families),
        "attempted": len(evidence),
        "bt2_components": len(singles),
        "default": sum(int(r["default_branch"]) for r in singles),
        "exceptions": sum(bool(r["error"]) for r in evidence),
        "suppressed": sum(int(r["suppressed_before_pack"]) for r in evidence),
        "operation_conflicts": sum(
            int(r["operation_pass_full_reject"]) for r in singles
        ),
        "gate": dict(Counter(x["gate"] for x in singles)),
        "rows_by_operation": dict(Counter(x["operation"] for x in singles)),
    }
    if (folder.parent / "core-breakthrough002").is_dir():
        baseline = folder.parent / "core-breakthrough002"
        frozen = read(baseline, "bt09-development.csv")
        if {x["family"] for x in frozen} != set(groups):
            raise ValueError("different historical cohort")
        for x in frozen:
            y = groups[x["family"]]
            for a, b in (
                ("raw", "raw"),
                ("byte", "byte"),
                ("normalized", "normalized"),
                ("component_rows", "retained_components"),
                ("substantive", "eligible_edits"),
            ):
                if x[a] != y[b]:
                    raise ValueError(f"family count drift {x['family']} {a}")
        counts = {
            x["op"]: int(x["generated"])
            for x in read(baseline, "bt09-exposure.csv")
            if x["op"].startswith("bt2-C")
        }
        if counts != report["rows_by_operation"]:
            raise ValueError("historical operation counts changed")
    return report


if __name__ == "__main__":
    print(json.dumps(recount(Path(sys.argv[1])), indent=2))
