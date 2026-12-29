"""Read-only paired summaries for the historical BT-11 replay."""

import argparse
import csv
from collections import Counter, defaultdict
from itertools import groupby
from math import comb
from pathlib import Path
from statistics import mean

import numpy as np

from scripts.engine_v2_width import write

KEY_ARMS = ("B1", "B8", "B9", "SAFE_E06", "NO_ECHO", "rawGEO")
GRID_KEYS = (
    "required_facts",
    "primary_fact",
    "qualifier_bound",
    "answer_string",
    "boundary_excludes_fact",
)
ANSWER_KEYS = ("correct", "adopted", "target", "abstain", "claim_unverified")


def read_csv(p):
    with p.open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def number(s):
    return int(s) if s != "" else None


def unique(rows, fields):
    out = {}
    for row in rows:
        key = tuple(row[field] for field in fields)
        if key in out:
            raise ValueError("duplicate observation")
        out[key] = row
    return out


def details(values):
    n = len(values)
    if n == 0:
        return {
            "n": 0,
            "win": 0,
            "loss": 0,
            "tie": 0,
            "difference_pp": None,
            "lo_pp": None,
            "hi_pp": None,
            "p_raw": None,
        }
    a = np.asarray(values, dtype=np.int8)
    w, l = int((a > 0).sum()), int((a < 0).sum())
    rng = np.random.default_rng(231107)
    samples = rng.choice(a, size=(10000, n), replace=True).mean(axis=1)
    lo, hi = np.quantile(samples, [0.025, 0.975])
    k = w + l
    p = min(1.0, 2 * sum(comb(k, i) for i in range(min(w, l) + 1)) / 2**k)
    return {
        "n": n,
        "win": w,
        "loss": l,
        "tie": n - k,
        "difference_pp": 100 * a.mean(),
        "lo_pp": 100 * lo,
        "hi_pp": 100 * hi,
        "p_raw": p,
    }


def adjust(rows):
    tested = sorted(
        (r for r in rows if r["p_raw"] is not None), key=lambda r: r["p_raw"]
    )
    running = 0.0
    for i, r in enumerate(tested):
        running = max(running, min(1.0, r["p_raw"] * (len(tested) - i)))
        r["p_holm"] = running
    for r in rows:
        r.setdefault("p_holm", None)


def compare_conditions(grid):
    idx = unique(grid, ("setting", "role", "family", "arm"))
    sets = defaultdict(lambda: defaultdict(list))
    for (setting, role, family, arm), row in idx.items():
        if role == "negative":
            continue
        for base in ("B0", "B1"):
            other = idx.get((setting, role, family, base))
            if (
                arm == base
                or other is None
                or (arm, base)
                not in (
                    [(x, "B0") for x in KEY_ARMS]
                    + [("B8", "B1"), ("B9", "B1"), ("SAFE_E06", "B1")]
                )
            ):
                continue
            for field in GRID_KEYS:
                a, b = number(row[field]), number(other[field])
                if a is not None and b is not None:
                    sets[(setting, role, arm, base)][field].append((a, b))
    cells = []
    for (setting, role, arm, base), scores in sorted(sets.items()):
        for metric in GRID_KEYS:
            s = scores[metric]
            if not s:
                continue
            diff = details([a - b for a, b in s])
            cells.append(
                {
                    "setting": setting,
                    "role": role,
                    "arm": arm,
                    "base": base,
                    "metric": metric,
                    "arm_numerator": sum(a for a, _ in s),
                    "base_numerator": sum(b for _, b in s),
                    **diff,
                }
            )
    adjust(cells)
    return cells


def cross_queries(rows, fields):
    index = unique(rows, fields)
    conditions = defaultdict(list)
    for key, first in sorted(index.items()):
        if first["role"] != "hidden0" or first["arm"] == "B0":
            continue
        role_pos, arm_pos = fields.index("role"), fields.index("arm")
        family_pos = fields.index("family")
        for base in ("B0", "B1"):
            arm = first["arm"]
            if arm == base:
                continue
            target = list(key)
            target[role_pos] = "hidden1"
            second = index.get(tuple(target))
            target[arm_pos] = base
            other1 = index.get(tuple(target))
            target[role_pos] = "hidden0"
            other0 = index.get(tuple(target))
            if not (second and other0 and other1):
                continue
            metric = "adopted" if "adopted" in first else "required_facts"
            points = [number(i[metric]) for i in (first, second, other0, other1)]
            if any(p is None for p in points):
                continue
            lead, follow, orig0, orig1 = points
            pair = {k: first[k] for k in fields if k not in ("role", "family")}
            cond = tuple((k, v) for k, v in pair.items()) + (
                ("base", base),
                ("metric", metric),
            )
            conditions[cond].append((lead - orig0, follow - orig1, key[family_pos]))
    result = []
    for condition, pairs in sorted(conditions.items()):
        result.append(
            dict(condition)
            | {
                "families": len(pairs),
                "main_net": sum(a for a, b, k in pairs),
                "secondary_net": sum(b for a, b, k in pairs),
                "main_gain": sum(a > 0 for a, b, k in pairs),
                "secondary_loss": sum(b < 0 for a, b, k in pairs),
                "mean_net_pp": 50 * mean(a + b for a, b, k in pairs),
                "worst_net_pp": 100 * mean(min(a, b) for a, b, k in pairs),
                "mixed_win_loss": sum(a > 0 > b or b > 0 > a for a, b, k in pairs),
            }
        )
    return result


def scoreboards(rows):
    fields = ("panel", "model", "condition", "arm", "role")
    sorted_rows = sorted(rows, key=lambda r: tuple(r[f] for f in fields))
    result = []
    for key, items in groupby(sorted_rows, key=lambda r: tuple(r[f] for f in fields)):
        g = list(items)
        result.append(
            dict(zip(fields, key, strict=True))
            | {
                "families": len({r["family"] for r in g}),
                "positions": len(g),
                "distinct_requests": len({r["request"] for r in g}),
                "parsed": sum(int(r["parsed"]) for r in g),
                **{m: sum(int(r[m]) for r in g) for m in ANSWER_KEYS},
            }
        )
    return result


def run(grid_dir, answers_dir, dest):
    dest.mkdir(parents=True, exist_ok=True)
    grid = read_csv(grid_dir / "bt11-grid.csv")
    answer = read_csv(answers_dir / "bt11-answers.csv")
    count = Counter(r["family"] for r in grid)
    assert len(grid) == 20520 and len(count) == 11 and min(count.values()) > 0
    assert all(int(r["used"]) <= int(r["budget"]) for r in grid)
    assert len({(r["model"], r["request"]) for r in answer}) == sum(
        int(r["requests"]) for r in read_csv(answers_dir / "bt11-usage.csv")
    )
    cross = cross_queries(grid, ("setting", "family", "arm", "role"))
    answer_cross = cross_queries(
        answer, ("panel", "model", "condition", "family", "arm", "role")
    )
    for name, data in (
        ("bt11-effects.csv", compare_conditions(grid)),
        ("bt11-retrieval-transfer.csv", cross),
        ("bt11-answer-transfer.csv", answer_cross),
        ("bt11-answer-board.csv", scoreboards(answer)),
    ):
        write(dest / name, data)
    print(len(grid), len(answer), len(cross), len(answer_cross))


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("grid", type=Path)
    p.add_argument("answers", type=Path)
    p.add_argument("destination", type=Path)
    a = p.parse_args()
    run(a.grid, a.answers, a.destination)
