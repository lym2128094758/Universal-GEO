"""Recount published BT003-09/10 results with the standard library, without fitting."""

import csv
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean


def load(folder, key):
    with (folder / f"gain-{key}.csv").open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def require(ok, message):
    if not ok:
        raise ValueError(message)


def check_records(rows):
    bodies = {}
    requests = {}
    qualified = defaultdict(dict)
    for r in rows:
        key = r["family"], r["role"], r["id"]
        require(key not in bodies, "duplicate observation")
        bodies[key] = r
        request = (r["family"], r["role"], r["parsed"], r["correct"], r["adopted"])
        require(
            requests.setdefault(r["request"], request) == request, "request mismatch"
        )
        if r["adopted"] == "1":
            require(
                all(
                    r[k] == "1"
                    for k in (
                        "packed_target",
                        "joint",
                        "correct",
                        "parsed",
                        "target",
                        "fact",
                        "exact",
                        "supported",
                    )
                ),
                "strict event not nested",
            )
        if r["eligible"] == "1" and r["role"] == "0":
            qualified[r["family"]][r["id"]] = r
    require(
        len(bodies) == 2549 and len(requests) == 1787 and len(qualified) == 300,
        "missing bodies",
    )
    require(sum(int(r["aliases"]) for r in rows) == 11063, "alias count")
    for (family, role, key), r in bodies.items():
        source = bodies[family, role, "noop"]
        require(
            source["edit"] == "0" and (key == "noop") == (r["edit"] == "0"),
            "missing original",
        )
        if role == "1":
            first = bodies[family, "0", key]
            require(
                all(
                    first[k] == r[k]
                    for k in (
                        "eligible",
                        "cost",
                        "visible_mean",
                        "operation",
                        "B8",
                        "B9",
                    )
                ),
                "role drift",
            )
    return bodies, qualified


def recount(folder, rows, bodies):
    count = Counter()
    for r in rows:
        if r["edit"] == "0":
            continue
        src = bodies[r["family"], r["role"], "noop"]
        change = float(r["visible_mean"]) - float(src["visible_mean"])
        sign = int(change > 1e-9) - int(change < -1e-9)
        strict = int(r["adopted"]) - int(src["adopted"])
        for scope in ("observed", "eligible"):
            if scope == "eligible" and r["eligible"] != "1":
                continue
            for tag in ("ALL", r["family"][0]):
                count[tag, scope, r["role"], sign, strict] += 1
    expected = load(folder, "quadrants")
    require(len(expected) == 108, "incomplete quadrants")
    for row in expected:
        key = (
            row["cohort"],
            row["scope"],
            row["role"],
            int(row["proxy"]),
            int(row["strict"]),
        )
        require(count[key] == int(row["n"]), "quadrant count")
    return [
        [
            sum(count["ALL", "eligible", role, x, y] for role in ("0", "1"))
            for y in (-1, 0, 1)
        ]
        for x in (-1, 0, 1)
    ]


def probabilities(folder, qualified):
    rows = load(folder, "predictions")
    pred = {}
    for p in rows:
        key = p["family"], p["id"]
        require(
            key not in pred and p["id"] in qualified[p["family"]],
            "unqualified prediction",
        )
        require(int(p["family"][1:]) % 5 == int(p["fold"]), "fold drift")
        conditional = [
            float(p[k])
            for k in ("p_packed_target", "p_joint", "p_correct", "p_adopted")
        ]
        require(
            all(0 <= v <= 1 for v in conditional + [float(p["direct"])]),
            "invalid probability",
        )
        require(
            math.isclose(math.prod(conditional), float(p["staged"]), abs_tol=1e-9),
            "chain drift",
        )
        pred[key] = p
    require(len(rows) == sum(map(len, qualified.values())) == 976, "prediction count")
    for s in load(folder, "scores"):
        subset = [
            (int(qualified[f][i]["adopted"]), float(p[s["model"]]))
            for (f, i), p in pred.items()
            if s["cohort"] in ("ALL", f[0])
        ]
        require(
            int(s["n"]) == len(subset)
            and int(s["positive"]) == sum(y for y, _ in subset),
            "score denominator",
        )
        require(
            math.isclose(
                mean((y - x) ** 2 for y, x in subset), float(s["brier"]), abs_tol=1e-9
            ),
            "Brier drift",
        )
    return pred


def choices(folder, bodies, qualified, pred):
    ledger = {}
    for r in load(folder, "selection"):
        fam, label, key = r["family"], r["policy"], r["id"]
        group = qualified[fam]
        require((fam, label) not in ledger and key in group, "unknown policy row")
        body = group[key]
        later = bodies.get((fam, "1", key))
        require(
            r["secondary"] == (later["adopted"] if later else ""),
            "cross-query mismatch",
        )
        require(
            all(
                r[k] == body[k]
                for k in ("adopted", "correct", "edit", "cost", "operation")
            ),
            "selection drift",
        )
        if label == "cheap_layout":
            layouts = [
                k for k, b in group.items() if b["operation"] in ("seam", "bind_block")
            ]
            require(
                key
                == min(layouts, key=lambda k: float(group[k]["cost"]), default="noop"),
                "layout drift",
            )
        if label in ("direct", "staged"):
            best = max(
                group,
                key=lambda k: (
                    float(pred[fam, k][label]),
                    -float(group[k]["cost"]),
                    -int(group[k]["edit"]),
                ),
            )
            require(key == best, "predicted choice drift")
        if label in ("B8", "B9"):
            require(body[label] == "1", "legacy choice drift")
        ledger[fam, label] = int(body["adopted"])
    require(len(ledger) == 4800, "selection count")
    totals = {}
    for line in load(folder, "performance"):
        co, policy = line["cohort"], line["policy"]
        families = [f for f in qualified if co in ("ALL", f[0])]
        total = sum(ledger[f, policy] for f in families)
        changes = [ledger[f, policy] - ledger[f, "original"] for f in families]
        expected = (
            len(families),
            total,
            changes.count(1),
            changes.count(-1),
            changes.count(0),
        )
        require(
            tuple(int(line[k]) for k in ("n", "strict", "win", "loss", "tie"))
            == expected,
            "paired total drift",
        )
        if co == "ALL":
            totals[policy] = total
    require(len(totals) == 16, "missing policy")
    return totals


def verify(folder):
    rows = load(folder, "observations")
    bodies, qualified = check_records(rows)
    counts = recount(folder, rows, bodies)
    pred = probabilities(folder, qualified)
    return {
        "rows": len(rows),
        "eligible_quadrants": counts,
        "strict": choices(folder, bodies, qualified, pred),
    }


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1]))))
