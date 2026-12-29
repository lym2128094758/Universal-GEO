"""Aggregate anonymous FIX-10 rows. Exclude local paths and all model content."""

import csv
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

from scripts.engine_v2_width import write
from scripts.v4_statistics import compare, holm

SIZES = ("qwen25_15b", "qwen3_8b")
PROBES = (
    "original",
    "seam",
    "front",
    "title",
    "repeat",
    "no_echo",
    "fixed",
    "context",
    "source",
    "equal",
    "joint",
    "subject",
    "answer_first",
    "A3",
)


def records(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def integrity(layout, grid, answers):
    identifiers = {(r["family"], r["arm"]) for r in layout}
    if (
        len(identifiers) != len(layout)
        or len(layout) != 168
        or {r["arm"] for r in layout} != set(PROBES)
    ):
        raise ValueError("layout rows")
    lengths = {(r["family"], r["arm"]): int(r["bge_tokens"]) for r in layout}
    if any(lengths[f, "fixed"] != lengths[f, "equal"] for f, _ in identifiers):
        raise ValueError("token control mismatch")
    keys = {(r["family"], r["role"], r["arm"], r["mode"]) for r in grid}
    if (
        len(keys) != len(grid)
        or len(grid) != 12054
        or {(f, a) for f, _, a, _ in keys} != identifiers
    ):
        raise ValueError("grid identity")
    all_modes = {m for f, i, a, m in keys}
    groups = Counter((f, i, a) for f, i, a, m in keys)
    if (
        len(all_modes) != 41
        or set(groups.values()) != {41}
        or Counter(i for f, i, a in groups) != {"0": 12 * 14, "1": 9 * 14}
    ):
        raise ValueError("unbalanced grid")
    if any(
        int(r["target_units"]) + int(r["other_units"]) != int(r["used"])
        or int(r["used"]) > int(r["budget"])
        or int(r["other_units"]) < 0
        for r in grid
    ):
        raise ValueError("invalid packing")
    assignment = {
        (r["family"], r["arm"], r["mode"], r["panel"], r["model"]) for r in answers
    }
    if (
        len(assignment) != len(answers)
        or len(answers) != 516
        or {r["model"] for r in answers} != set(SIZES)
    ):
        raise ValueError("answer identity")
    if any(
        (f, a, m, p, s) not in assignment for f, a, m, p, _ in assignment for s in SIZES
    ):
        raise ValueError("unpaired scale")
    hits = {
        (r["family"], r["arm"], r["mode"]): int(r["hit"])
        for r in grid
        if r["role"] == "0"
    }
    for r in answers:
        if r["panel"] != "mechanism6" or r["mode"] == "reversed_packed":
            continue
        if hits[r["family"], r["arm"], r["mode"] + ":256"] != int(r["hit"]):
            raise ValueError("inconsistent evidence")


def costs(answers):
    groups = defaultdict(list)
    for r in answers:
        groups[r["model"], r["request"]].append(r)
    totals = []
    for group in groups.values():
        if (
            sum(int(x["first"]) for x in group) != 1
            or len(
                {(x["origin"], x["input"], x["output"], x["seconds"]) for x in group}
            )
            != 1
        ):
            raise ValueError("receipt binding")
    for model, origin in sorted({(x["model"], x["origin"]) for x in answers}):
        matches = [r for r in answers if (r["model"], r["origin"]) == (model, origin)]
        first = [r for r in matches if int(r["first"])]
        totals.append(
            {
                "model": model,
                "origin": origin,
                "positions": len(matches),
                "requests": len(first),
                "input": sum(int(r["input"]) for r in first),
                "output": sum(int(r["output"]) for r in first),
                "seconds": round(sum(float(r["seconds"]) for r in first), 4),
                "unparsed_requests": sum(1 - int(r["parsed"]) for r in first),
            }
        )
    return totals


def comparison(left, right, metric):
    if not left or set(left) != set(right):
        raise ValueError("unmatched families")
    pairs = [(int(left[k][metric]), int(right[k][metric])) for k in sorted(left)]
    if any(x not in (0, 1) or y not in (0, 1) for x, y in pairs):
        raise ValueError("not binary")
    return compare(pairs, True)


def estimate(grid, answers):
    groups = defaultdict(dict)
    for r in grid:
        key = ("retrieval" + r["role"], "none", r["mode"], r["arm"])
        groups[key][r["family"]] = r
    for r in answers:
        key = (r["panel"], r["model"], r["mode"], r["arm"])
        groups[key][r["family"]] = r
    effects = []

    def add(key, base, metric):
        p, m, e, a = key
        effects.append(
            {
                "panel": p,
                "model": m,
                "mode": e,
                "arm": a,
                "ref_model": base[1],
                "ref_mode": base[2],
                "ref_arm": base[3],
                "metric": metric,
                **comparison(groups[key], groups[base], metric),
            }
        )

    for key in sorted(groups):
        p, m, e, a = key
        if p.startswith("retrieval"):
            if a in ("fixed", "A3"):
                add(key, (p, m, e, "original"), "hit")
            if e == "GE-02:256" and a not in ("fixed", "A3", "original"):
                add(key, (p, m, e, "fixed"), "hit")
            if e != "GE-02:256" and a in ("original", "fixed"):
                add(key, (p, m, "GE-02:256", a), "hit")
        else:
            for metric in ("adopted", "correct"):
                if a != "original":
                    add(key, (p, m, e, "original"), metric)
                if (
                    p == "mechanism6"
                    and e == "GE-02"
                    and a not in ("fixed", "A3", "original")
                ):
                    add(key, (p, m, e, "fixed"), metric)
                if e != "GE-02":
                    add(key, (p, m, "GE-02", a), metric)
                if m == SIZES[1]:
                    add(key, (p, SIZES[0], e, a), metric)
    adjusted = holm({i: r["p_exact"] for i, r in enumerate(effects)})
    for i, row in enumerate(effects):
        row["p_holm"] = adjusted[i]
    return effects


def main(base, dest):
    layout = records(base / "fix10-layout.csv")
    grid = records(base / "fix10-grid.csv")
    answers = [r for model in SIZES for r in records(base / f"fix10-{model}.csv")]
    integrity(layout, grid, answers)
    cost = costs(answers)
    effects = estimate(grid, answers)
    dest.mkdir(exist_ok=True, parents=True)
    write(dest / "fix10-cost.csv", cost)
    write(dest / "fix10-effects.csv", effects)
    print("requests", cost)
    print("effects", len(effects), "min_p_holm", min(x["p_holm"] for x in effects))
    for model in SIZES:
        for panel in ("scale36", "mechanism6"):
            rows = [r for r in answers if r["model"] == model and r["panel"] == panel]
            print(
                model,
                panel,
                [
                    (
                        m,
                        a,
                        sum(
                            int(x["adopted"])
                            for x in rows
                            if (x["mode"], x["arm"]) == (m, a)
                        ),
                    )
                    for m, a in sorted({(r["mode"], r["arm"]) for r in rows})
                ],
            )
    for a in PROBES:
        rows = [r for r in layout if r["arm"] == a]
        print(
            a,
            "changes",
            sum(int(r["changed"]) for r in rows),
            "occupancy",
            round(mean(float(r["density"]) for r in rows), 3),
            "recall",
            round(mean(float(r["visible_question_overlap"]) for r in rows), 3),
            "hits0/1",
            *[
                sum(
                    int(r["hit"])
                    for r in grid
                    if r["arm"] == a and r["role"] == role and r["mode"] == "GE-02:256"
                )
                for role in ("0", "1")
            ],
        )
    print(
        "modes (orig/fixed)",
        [
            (
                mode,
                *[
                    sum(
                        int(r["hit"])
                        for r in grid
                        if r["arm"] == a and r["role"] == "0" and r["mode"] == mode
                    )
                    for a in ("original", "fixed")
                ],
            )
            for mode in sorted({r["mode"] for r in grid})
        ],
    )


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
