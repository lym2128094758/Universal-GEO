"""Replay independent whole-sentence edits on real intermediate bodies before planning."""

import sys
from itertools import permutations
from pathlib import Path
from statistics import mean

from geo.build_planning import plan
from geo.build_strategy import fingerprint
from geo.studio.core002_patch import check, facts
from geo.studio.engine_v3_guard import certify, render
from geo.studio.engine_v3_lab import (
    locations,
    measure,
    proposals,
    slices,
    stops,
    validate,
)
from scripts.engine_v3_cases import examples, make, write

PAIRS = [
    (1, 2),
    (9, 10),
    (6, 4),
    (4, 14),
    (2, 8),
    (5, 15),
    (12, 3),
    (7, 13),
    (8, 1),
    (1, 6),
    (2, 6),
]


def compare(t, qs):
    loc = locations(t, qs)
    anchors = [next((t[a:b] for a, b, q in loc if q == x), "") for x in qs]
    initial = measure(t, qs, anchors)

    def evaluate(v):
        scores = measure(v, qs, anchors)
        ds = [s["value"] - y["value"] for s, y in zip(scores, initial, strict=True)]
        return mean(ds), min(ds)

    def options(text, idx, used):
        for op, rs, q in proposals(text, qs, [idx], 3):
            targets = {text[a:b] for a, b in rs}
            if targets & used or any(x not in t for x in targets):
                continue
            v = render(text, op, rs, q)
            g = certify(
                text,
                v,
                op,
                rs,
                q,
                authorized=True,
                version=fingerprint(text),
                queries=qs,
            )
            if not g["eligible"]:
                continue
            gain, worst = evaluate(v)
            yield {
                "op": op,
                "gain": gain,
                "targets": targets,
                "body": v,
                "worst": worst,
                "overall": check(t, v, qs)[0],
                "features": (len(facts(v)), len(slices(v)), len(locations(v, qs))),
            }

    singles = {
        i: list(options(t, i, set())) for i in {x for pair in PAIRS for x in pair}
    }
    traces = []
    choices = {}
    for a, b in (x for pair in PAIRS for x in permutations(pair)):
        try:
            validate([a, b])
        except ValueError as exc:
            traces.append([a, b, str(exc)] + [None] * 9)
            continue
        paths = []
        for one in singles[a]:
            for two in options(one["body"], b, one["targets"]):
                base = next(
                    (
                        x
                        for x in singles[b]
                        if x["op"] == two["op"] and x["targets"] == two["targets"]
                    ),
                    None,
                )
                if not base:
                    continue
                paths.append((one, two, base))
        if not paths:
            traces.append([a, b, "没有独立可验证的第二步"] + [None] * 9)
            continue
        for x, y, z in paths:
            ready = (
                y["overall"] == "PASS" and min(x["worst"], y["worst"], z["worst"]) >= 0
            )
            traces.append(
                [
                    a,
                    b,
                    "可比" if ready else "仅观测 " + y["overall"],
                    x["op"],
                    y["op"],
                    x["gain"],
                    z["gain"],
                    y["gain"],
                    y["gain"] - x["gain"],
                    y["gain"] - x["gain"] - z["gain"],
                    str(x["features"]),
                    str(y["features"]),
                ]
            )
            if ready:
                for u in (x, z):
                    k = (u["op"], tuple(sorted(u["targets"])))
                    choices[k] = u["gain"]
                choices[
                    (
                        x["op"],
                        tuple(sorted(x["targets"])),
                        y["op"],
                        tuple(sorted(y["targets"])),
                    )
                ] = y["gain"]
    return traces, choices


def planning(t, qs, choices):
    if not choices:
        return []
    keys = {k: f"STEP{i:03}" for i, k in enumerate(choices)}
    acts = []
    for k, name in keys.items():
        parent = keys.get(k[:2]) if len(k) == 4 else None
        acts.append(
            {
                "id": name,
                "gain": round(choices[k] * 100000)
                - (round(choices[k[:2]] * 100000) if parent else 0),
                "cost": 1,
                "after": [parent] if parent else [],
                "excludes": [
                    v
                    for u, v in keys.items()
                    if u != k and not (u == k[:2] or k == u[:2])
                ],
                "evidence": [fingerprint(t)],
                "queries": [fingerprint(qs[0])],
            }
        )
    problem = {
        "actions": acts,
        "article": fingerprint(t),
        "steps": 2,
        "budget": 2,
        "authorized": [fingerprint(t)],
        "queries": [fingerprint(qs[0])],
    }
    score = {keys[k]: v for k, v in choices.items()}
    first = max([0] + [v for k, v in choices.items() if len(k) == 2])
    results = [
        ["BEST_SINGLE", first, 1],
        ["FIXED_ORDER", next(v for k, v in choices.items() if len(k) == 4), 2],
    ]
    for k in (
        "GREEDY",
        "STATIC_CP_SAT",
        "ROLLING_H2",
        "BEAM_SEARCH",
        "MEMOIZED_DP",
        "EXHAUSTIVE_SEARCH",
    ):
        run = plan(problem, k, time_ms=2000, node_limit=8000)
        path = run["operations"]
        results.append([k, score[path[-1]] if path else 0, len(path)])
    return results


def run(out):
    out.mkdir(exist_ok=True, parents=True)
    paths = []
    plans = []
    for i, (_, _, t, qs) in enumerate(examples(), 1):
        if stops(make(i, t, qs)):
            continue
        records, choices = compare(t, qs)
        paths.extend([[i, *r] for r in records])
        plans.extend([[i, *r] for r in planning(t, qs, choices)])
    write(
        out / "combinations.csv",
        "案例|先|后|状态|动作一|动作二|单独一|单独二|组合|条件边际|交互|一步事实切片机会|二步事实切片机会",
        paths,
    )
    write(out / "planning.csv", "案例|算法|代理增益|步数", plans)
    print(len(paths), len(plans), [x for x in paths if x[3] == "可比"][:2])


if __name__ == "__main__":
    run(Path(sys.argv[1]))
