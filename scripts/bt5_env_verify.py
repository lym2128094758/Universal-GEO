"""Recompute the BT005 historical panels using Python's standard library alone."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from itertools import product
from math import isclose, log2
from pathlib import Path


def read(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def load(path):
    return json.loads(path.read_bytes())


def require(test, msg):
    if not test:
        raise ValueError(msg)


def row_metrics(r):
    mask, n, first = int(r["top_mask"]), int(r["relevant"]), int(r["first"] or 0)
    rank = [i + 1 for i in range(3) if mask & (1 << i)]
    require(
        0 <= mask <= 7 and len(rank) <= n and first >= 0 and (n or not first),
        "impossible rank",
    )
    require(
        (rank and first == rank[0]) or (not rank and (not first or first > 3)),
        "rank drift",
    )
    score = sum(1 / log2(i + 1) for i in rank)
    best = sum(1 / log2(i + 1) for i in range(1, min(3, n) + 1))
    values = {
        "hit1": int(first == 1),
        "hit3": int(bool(rank)),
        "rr": 1 / first if first else 0,
        "recall3": len(rank) / n if n else None,
        "ndcg3": score / best if n else None,
    }
    for k in ("complete", "minimal", "minimal_absent", "minimal_fracture"):
        require(
            r[k] in ("0", "1") or k != "complete" and not r[k], "invalid binary outcome"
        )
        values[k] = int(r[k]) if r[k] else None
    require(
        (values["minimal"] is None) == (values["minimal_absent"] is None),
        "proof denominator",
    )
    require(
        (values["minimal_fracture"] is None) == (values["minimal_absent"] != 0),
        "proof status",
    )
    require(
        not values["minimal"]
        or not (values["minimal_absent"] or values["minimal_fracture"]),
        "impossible proof",
    )
    require(not values["complete"] or first, "impossible anchor")
    return values


def check_group(group, summary, n):
    original = {}
    edits = []
    ids = set()
    for r in group:
        identity = r["family"], r["role"]
        arm = (*identity, r["arm"])
        require(arm not in ids, "duplicate record")
        ids.add(arm)
        require(0 <= int(r["used"]) <= int(r.get("budget", 256)), "budget")
        values = row_metrics(r)
        if r["arm"] == "NO_OP":
            original[identity] = values
        else:
            edits.append((identity, values["complete"]))
    require(
        set(original) == set(product((f"F{i:03}" for i in range(1, 201)), ("0", "1"))),
        "incomplete original",
    )
    require(len(edits) == n, "edit count")
    d = Counter(v - original[key]["complete"] for key, v in edits)
    for k, v in {
        "original": len(original),
        "pairs": len(edits),
        "win": d[1],
        "loss": d[-1],
        "tie": d[0],
    }.items():
        require(v == int(summary[k]), "incorrect " + k)
    for k in next(iter(original.values())):
        obs = [v[k] for v in original.values() if v[k] is not None]
        require(len(obs) == int(summary[k + "_n"]), "incorrect denominator " + k)
        if obs:
            require(
                isclose(
                    sum(obs) / len(obs), float(summary[k + "_mean"]), abs_tol=1e-12
                ),
                "incorrect mean " + k,
            )
        else:
            require(not summary[k + "_mean"], "missing treated as observed")
    require(int(summary["minimal_n"]) == 4, "imputed proof")
    if summary.get("scenario") == "fixed_source":
        require(any(v["rr"] for v in original.values()), "empty fixed-source baseline")
    return ids


def panels(root):
    engines = [f"GE-0{i}" for i in range(1, 7)]
    scenarios = ("ranked", "fixed_source", "reverse", "strong", "none", "four")
    grid = read(root / "env-engine-summary.csv")
    samples = read(root / "env-slice-summary.csv")
    totals = [0, 0]
    expected = {}
    for idx, kind in enumerate([*engines, "slices"]):
        is_slice = kind == "slices"
        rows = read(root / ("env-slices.csv" if is_slice else f"env-grid-{kind}.csv"))
        totals[int(is_slice)] += len(rows)
        summary = samples if is_slice else [r for r in grid if r["engine"] == kind]
        keys = ("cutter", "width", "cutoff") if is_slice else ("scenario", "budget")
        groups = defaultdict(list)
        for row in rows:
            require(is_slice or row["engine"] == kind, "engine drift")
            groups[tuple(row[k] for k in keys)].append(row)
        configs = (
            {
                (a, b, str(c))
                for a, b in (
                    ("fixed", "120"),
                    ("window", "120"),
                    ("paragraph", "120"),
                    ("paragraph", "256"),
                )
                for c in (1, 3, 10)
            }
            if is_slice
            else set(product(scenarios, ("120", "256", "512")))
        )
        require(
            set(groups) == configs and len(summary) == len(configs),
            "configuration drift",
        )
        for line in summary:
            key = tuple(line[k] for k in keys)
            n = 874 if is_slice or line["scenario"] == "ranked" else 268
            ids = check_group(groups.pop(key), line, n)
            require(ids == expected.setdefault(n, ids), "unmatched arms")
    require(
        len(grid) == 108 and len(samples) == 12 and expected[268] <= expected[874],
        "bad panel",
    )
    info = load(root / "env-summary.json")
    require(totals == [info["positions"], info["slices"]], "panel total")
    return totals


def receipts(root):
    rows = read(root / "env-invalid-requests.csv")
    info = load(root / "env-invalid-summary.json")
    ok = [r for r in rows if r["valid"] == "1"]
    missing = [r for r in rows if r["valid"] == "0"]
    require(
        len({r["request"] for r in rows}) == len(rows) == 81
        and len(ok) == 42
        and len(missing) == 39,
        "request count",
    )
    require(
        sum(int(r["aliases"]) for r in rows) == info["raw_rows"] == 480,
        "assignment count",
    )
    require(
        all(
            r["finish"] == "length"
            and r["output_tokens"] == r["limit"] == "180"
            and r["schema_valid"] == "0"
            and r["reason"] == "OUTPUT_TOKEN_LIMIT"
            and not any(r[k] for k in ("A", "V", "strict"))
            for r in missing
        ),
        "missing labels",
    )
    wins = sum(int(r["strict"]) for r in ok)
    require(
        wins == info["strict_observed"] == 10
        and len(missing) == info["invalid_requests"],
        "wrong endpoint",
    )
    require(
        info["complete_case_rate"] == wins / len(ok)
        and info["conservative_rate"] == wins / len(rows)
        and info["optimistic_bound"] == (wins + len(missing)) / len(rows),
        "invalid limits",
    )
    return len(missing)


def ledger(root):
    candidates = read(root / "planning-candidates.csv")
    panel = read(root / "planning-opportunities.csv")
    plan = load(root / "planning-summary.json")
    methods = read(root / "planning-methods.csv")
    by_id = {(r["family"], r["candidate"]): r for r in candidates}
    require(len(by_id) == len(candidates) == plan["candidates"], "candidate count")
    require(
        len({r["family"] for r in panel}) == len(panel) == plan["families"] == 200,
        "family count",
    )
    count = 0
    for f in panel:
        group = [r for r in candidates if r["family"] == f["family"]]
        singles = [r for r in group if r["mechanism"] != "joint_restructure"]
        kinds = {r["mechanism"] for r in singles}
        eligible = {
            r["mechanism"] for r in singles if r["eligible"] == r["changed"] == "1"
        }
        require(
            len(group) == int(f["proposals"])
            and len(kinds) == int(f["single_types"])
            and len(eligible) == int(f["eligible_types"]),
            "invalid opportunity",
        )
        require(
            not eligible and f["planner_input"] == "0" and f["retained"] == "NO_OP",
            "unsupported planner",
        )
        count += len(kinds) >= 2
    require(
        count == plan["families_two_proposed"]
        and plan["planning_status"] == "NOT_RUN_NO_ELIGIBLE_INPUT",
        "planning drift",
    )
    for method in methods:
        group = [r for r in candidates if r["mechanism"] == method["mechanism"]]
        require(
            len(group) == int(method["proposals"])
            and sum(int(r["proved"]) for r in group) == int(method["operation_proved"]),
            "method totals",
        )
        require(
            all(
                r["eligible"] == "0"
                and r["gate"] != "AUTO_PASS"
                and r["production"] == "False"
                for r in group
            ),
            "approval drift",
        )
    rows = read(root / "life-feedback.csv")
    seen = set()
    for r in rows:
        key = (r["family"], r["candidate"])
        ident = (*key, r["question"])
        source = by_id[key]
        require(
            ident not in seen and r["question"] in {"primary", "secondary"},
            "duplicate feedback",
        )
        seen.add(ident)
        require(
            all(
                r[k] == source[k]
                for k in ("body", "strategy_ref", "operation_ref", "mechanism", "gate")
            )
            and r["anchor_delta"] == source[r["question"] + "_delta"],
            "feedback drift",
        )
        require(
            not r["answer_delta"]
            and not r["citation_delta"]
            and r["production_update"] == r["dsl_executed"] == "False",
            "unsupported outcome",
        )
    info = load(root / "life-summary.json")
    require(
        len(seen) == 2 * len(candidates) == info["feedback_rows"]
        and len({(r["family"], r["body"]) for r in rows}) == info["bodies"],
        "feedback count",
    )
    require(
        not info["production_update"] and not info["new_models"], "production change"
    )
    return len(rows)


def verify(root):
    return {
        "grid_and_slices": panels(root),
        "missing_requests": receipts(root),
        "feedback": ledger(root),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("folder", type=Path)
    print(verify(parser.parse_args().folder))
