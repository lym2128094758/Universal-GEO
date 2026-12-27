"""Reproducible drift trials and separate-family GE comparisons. No platform access."""

import argparse
import math
import random
from collections import defaultdict
from datetime import date
from pathlib import Path
from statistics import mean

from geo.build_lifecycle.drift import monitor
from geo.studio.mvp_platform import SITES, calibration, tasks
from scripts.rd2_audit225 import read, store


def drift():
    result = []
    for scenario in (
        "stable",
        "abrupt",
        "gradual",
        "transient",
        "competitor",
        "version",
        "sparse",
        "cycle",
    ):
        for seed in range(40):
            rng = random.Random(seed + 929)
            ref = [rng.gauss(0, 1) for _ in range(50)]

            def shift(i, scenario=scenario):
                return (
                    {
                        "stable": 0,
                        "abrupt": 2,
                        "gradual": i / 12,
                        "transient": 2 if i < 2 else 0,
                        "competitor": 1,
                        "version": 0.5,
                        "sparse": 0,
                        "cycle": math.sin(i * math.pi / 7),
                    }[scenario]
                    if 0 <= i < 30
                    else 0
                )

            days = [
                i for i in range(-15, 60) if scenario != "sparse" or i < 0 or i % 4 == 0
            ]
            obs = [rng.gauss(0, 1) + shift(i) for i in days]
            for method, s in monitor(ref, obs).items():
                if method not in ("EWMA", "CUSUM", "WINDOW"):
                    continue
                hit = [days[i] for i in s["alerts"]]
                start = [i for i in hit if 0 <= i < 30]
                recovered = (
                    next(
                        (
                            i - 30
                            for i in days
                            if i >= 30
                            and i + 9 <= days[-1]
                            and len([d for d in days if i <= d < i + 10]) == 10
                            and not any(i <= d < i + 10 for d in hit)
                        ),
                        None,
                    )
                    if start
                    else None
                )
                result.append(
                    {
                        "scenario": scenario,
                        "seed": seed,
                        "method": method,
                        "n": len(obs),
                        "before": any(i < 0 for i in hit),
                        "delay": min(start, default=None),
                        "recovery": recovered,
                        "alerts": hit,
                        "low_volume": len(obs) < 50,
                    }
                )
    return result


def comparison(path):
    rows = read(path / "scored-local.json")
    table = {}
    for i in range(len(read(path / "schedule.json"))):
        for v in read(path / f"retrieval/{i:05}.json")["result"]:
            table[
                v["family"],
                v["config"]["generator"],
                v["config"]["engine_id"],
                v["qid"],
                v["arm"],
            ] = v["snapshot"]
    index = {}
    for r in rows:
        key = (r["family"], r["generator"], r["engine_id"], r["qid"], r["arm"])
        snap = table[key]
        sources = list(
            dict.fromkeys(
                "target" if s.startswith("T") else s for s in snap["roles"].values()
            )
        )
        cite = snap["roles"].get(r["source"]) if r["exact"] else None
        index[key] = {
            "sources": sources,
            "answer": r["answer"],
            "correct": r["correct"],
            "cite": "target" if cite and cite.startswith("T") else cite,
        }
    data = []
    for (family, m, e, q, a), v in index.items():
        if a != "A3" or e == "GE-02":
            continue

        def pair(engine, family=family, m=m, q=q):
            key = (family, m, engine, q)
            now = index[(*key, "A3")]
            return now | {
                "gain": int(now["correct"]) - int(index[(*key, "A0")]["correct"])
            }

        u, w = pair(e), pair("GE-02")
        data.append(
            dict(
                group="calibration"
                if family.split("-")[0] in ("DRCD", "MDN")
                else "validation",
                model=m,
                engine=e,
                citation_match=(u["cite"] == w["cite"])
                if u["cite"] or w["cite"]
                else None,
                **calibration(u, w),
            )
        )
    return data


def summarize(data, keys, fields):
    grouped = defaultdict(list)
    for r in data:
        grouped[tuple(r[k] for k in keys)].append(r)
    out = []
    for key, rows in grouped.items():
        v = dict(zip(keys, key, strict=True)) | {"n": len(rows)}
        for k in fields:
            x = [r[k] for r in rows if r[k] is not None]
            v[k] = mean(x) if x else None
            v[k + "_n"] = len(x)
        out.append(v)
    return out


def run(root, day):
    output = root / "platform"
    data = drift()
    pairs = comparison(root / "engine/smoke")
    store(output / "drift.json", data)
    store(output / "pairs.json", pairs)
    store(
        output / "probes.json",
        [
            dict(x, cycle=cycle)
            for p in SITES
            for cycle in ("weekly", "monthly", "alert")
            for x in tasks(day, cycle, p)
        ],
    )
    store(
        output / "summary.json",
        {
            "scope": "Synthetic drift and local model comparisons only. No commercial calibration.",
            "drift": summarize(
                data, ["scenario", "method"], ["before", "delay", "recovery"]
            ),
            "comparison": summarize(
                pairs,
                ["group", "engine"],
                [
                    "jaccard",
                    "top_k",
                    "spearman",
                    "kendall",
                    "position",
                    "tv",
                    "answer_overlap",
                    "direction",
                    "citation_match",
                ],
            ),
        },
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    parser.add_argument("day", type=date.fromisoformat)
    args = parser.parse_args()
    run(args.root, args.day)
