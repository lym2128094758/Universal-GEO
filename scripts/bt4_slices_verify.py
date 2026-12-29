"""Standard-library independent denominators, matched effects and sign reversals."""

import csv
import json
import math
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean


def table(root, name):
    with (root / ("slices-" + name + ".csv")).open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def verify_grid(rows, summary, fields, expected, n):
    groups = defaultdict(dict)
    for r in rows:
        key = tuple(r[k] for k in fields)
        identity = r["family"], r["role"], r["arm"]
        if (
            identity in groups[key]
            or r["arm"] not in ("original", "selected")
            or r["role"] not in ("0", "1")
            or not 0 <= int(r["used"]) <= int(r["budget"])
        ):
            raise ValueError("duplicate or invalid observation")
        groups[key][identity] = r
    if (
        len(summary) != expected
        or len(groups) != expected
        or set(groups) != {tuple(r[k] for k in fields) for r in summary}
    ):
        raise ValueError("grid mismatch")
    effects = defaultdict(list)
    ids = None
    for item in summary:
        key = tuple(item[k] for k in fields)
        group = groups[key]
        if ids is None:
            ids = set(group)
        if ids != set(group):
            raise ValueError("inconsistent grid families")
        original = [v for k, v in group.items() if k[2] == "original"]
        selected = [v for k, v in group.items() if k[2] == "selected"]
        if len(original) != n or len(selected) != 38:
            raise ValueError("wrong paired denominator")
        for col in (k[:-2] for k in item if k.endswith("_n")):
            vals = [float(r[col]) for r in original if r[col] != ""]
            if len(vals) != int(item[col + "_n"]) or (
                vals
                and not math.isclose(
                    mean(vals), float(item[col + "_mean"]), abs_tol=1e-10
                )
            ):
                raise ValueError("aggregate drift: " + col)
        ds = []
        for r in selected:
            a = group[r["family"], r["role"], "original"]
            d = int(r["complete"]) - int(a["complete"])
            ds.append(d)
            if d:
                missed = a if d == 1 else r
                reason = (
                    "absent"
                    if missed["anchor_present"] == "0"
                    else "fracture"
                    if missed["fracture"] == "1"
                    else "not_packed"
                )
                effects[r["family"], r["role"]].append((key, d, reason))
        if [ds.count(v) for v in (1, -1, 0)] != [
            int(item[k]) for k in ("win", "loss", "tie")
        ]:
            raise ValueError("paired total mismatch")
    sign_flips = []
    for (family, role), changes in effects.items():
        if {x[1] for x in changes} == {-1, 1}:
            sign_flips.append(
                {
                    "family": family,
                    "role": role,
                    "increase": next(x for x in changes if x[1] == 1),
                    "decrease": next(x for x in changes if x[1] == -1),
                }
            )
    return {
        "positions": len(rows),
        "settings": len(groups),
        "paired_questions": 38,
        "reversals": sign_flips,
    }


def verify(root):
    return {
        "slicing": verify_grid(
            table(root, "grid"),
            table(root, "aggregate"),
            ("chunker", "budget"),
            25,
            400,
        ),
        "engines": verify_grid(
            table(root, "engines"),
            table(root, "engine-aggregate"),
            ("engine", "setting", "budget"),
            240,
            38,
        ),
    }


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1]))))
