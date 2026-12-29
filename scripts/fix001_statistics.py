"""Summarize two frozen cohorts from local, version-bound receipts."""

import json
import sys
from collections import Counter, defaultdict
from itertools import groupby
from math import comb
from pathlib import Path

import numpy as np
from scipy.stats import binom

from geo.studio.fix001_select import oracle
from scripts.engine_v2_width import write
from scripts.fix001_pool import funnel
from scripts.fix001_trial import cohort, dirs, frozen
from scripts.rd2_audit225 import read

SECONDARY = {"B0", "rawGEO", "R1", "B3"}
METRICS = ("adopted", "correct", "hit", "complete")


def exact(wins, losses):
    n = wins + losses
    return min(1.0, 2 * sum(comb(n, k) for k in range(min(wins, losses) + 1)) / 2**n)


def power(n, rate, gain):
    d = np.arange(n + 1)
    c = binom.ppf(0.025, d, 0.5).astype(int)
    c -= binom.cdf(c, d, 0.5) >= 0.025
    return float(
        np.sum(binom.pmf(d, n, rate) * binom.sf(d - c - 1, d, (1 + gain / rate) / 2))
    )


def effect(rows, other, metric):
    left, right = [], []
    paired = []
    for item in rows:
        a, b = item["B8"], item[other]
        if a[metric] is None or b[metric] is None:
            continue
        left.append(a[metric])
        right.append(b[metric])
        if a["parsed"] and b["parsed"]:
            paired.append((left[-1], right[-1]))
    diff = np.array(left) - right
    n = len(diff)
    if not n:
        return None
    draws = np.random.default_rng(74021).integers(0, n, (10000, n))
    lo, hi = np.quantile(diff[draws].mean(axis=1), [0.025, 0.975])
    wins = int((diff > 0).sum())
    losses = int((diff < 0).sum())
    return {
        "n": n,
        "left": sum(left),
        "right": sum(right),
        "wins": wins,
        "losses": losses,
        "ties": n - wins - losses,
        "pp": float(100 * diff.mean()),
        "lo": float(100 * lo),
        "hi": float(100 * hi),
        "p": exact(wins, losses),
        "holm": "",
        "complete_n": len(paired),
        "complete_left": sum(a for a, b in paired),
        "complete_right": sum(b for a, b in paired),
    }


def aggregate(rows):
    arms = defaultdict(dict)
    for r in rows:
        key = r["cohort"], int(r["role"]), r["family"]
        if r["arm"] in arms[key]:
            raise ValueError("duplicate score")
        arms[key][r["arm"]] = r
    effects = []
    caps = []
    for (name, role), group in groupby(sorted(arms), key=lambda k: k[:2]):
        items = []
        for key in group:
            group_rows = arms[key]
            items.append(group_rows)
            caps.append(
                {"cohort": name, "role": role, "family": key[2]}
                | oracle(group_rows.values())
            )
        keys = sorted(set.intersection(*(set(r) for r in items)))
        start = len(effects)
        for a in keys:
            if a == "B8":
                continue
            for metric in METRICS:
                e = effect(items, a, metric)
                if e:
                    effects.append(
                        {"cohort": name, "role": role, "arm": a, "metric": metric} | e
                    )
        if name == "natural" and role == 0:
            adjust = sorted(
                (
                    e
                    for e in effects[start:]
                    if e["metric"] == "adopted" and e["arm"] in SECONDARY
                ),
                key=lambda e: e["p"],
            )
            assert len(adjust) == 4
            value = 0.0
            for i, e in enumerate(adjust):
                value = max(value, min(1.0, (4 - i) * e["p"]))
                e["holm"] = value
    return effects, caps


def main(root, out):
    all_rows = []
    summaries = {}
    usage = []
    funnels = []
    for p in dirs(root):
        name = cohort(p)
        docs = frozen(p)
        assert len(list((p / "qwen25_15b").glob("*.json"))) == len(docs)
        receipts = {}
        consumed = set()
        sub = []
        stats = Counter()
        for d in docs:
            k = d["id"]
            f = k + ".json"
            x = read(p / "chosen" / f)
            variants = x["versions"]
            selected = {
                r["text"]: r for r in x["preview"]["candidates"] if r["eligible"]
            }
            keyed = {}
            used = {}
            for v in ("B0", "B1", "rawGEO", "rawPlain", "R1", *variants):
                keyed.setdefault(variants[v], len(keyed))
            scores = read(p / "qwen25_15b" / f)
            assert len(scores) == len({(r["arm"], r["role"]) for r in scores})
            assert {r["arm"] for r in scores if r["role"] == 0} == set(variants)
            all_arms = {r["arm"] for r in scores if r["role"] == 1}
            assert not all_arms or all_arms == set(variants)
            stats["secondary"] += bool(all_arms)
            ordinary = read(p / "ordinary" / f)
            consumed.update(r["request"] for r in ordinary.values() if r.get("request"))
            for r in scores:
                arm = r["arm"]
                t = variants[arm]
                side = selected.get(t)
                status = int(side is not None)
                if arm in x["decisions"]:
                    side = next(
                        rr
                        for rr in x["preview"]["candidates"]
                        if rr["id"] == x["decisions"][arm]
                    )
                    assert side["text"] == t and side["eligible"]
                elif arm.startswith("candidate:"):
                    side = next(
                        rr
                        for rr in x["preview"]["candidates"]
                        if rr["id"] == arm.split(":", 1)[1]
                    )
                    assert side["eligible"] and side["text"] == t
                op = (
                    side["operation"]
                    if side
                    else {
                        "B1": "historical_short",
                        "rawGEO": "ordinary_geo",
                        "rawPlain": "plain",
                        "R1": "r1",
                    }[arm]
                )
                assert r["family"] == k and r["changed"] == int(t != d["text"])
                req = r["request"]
                receipts.setdefault(req, len(receipts) + 1)
                used.setdefault((t, r["role"]), req)
                assert used[t, r["role"]] == req
                all_rows.append(
                    {
                        "cohort": name,
                        "family": k,
                        "role": r["role"],
                        "arm": arm,
                        "variant_id": keyed[t],
                        "operation": op,
                        "changed": r["changed"],
                        "recommendable": status,
                        "parsed": r["parsed"],
                        "correct": r["correct"],
                        "adopted": r["adopted"],
                        "hit": r["hit"],
                        "complete": r["complete"],
                        "request_id": receipts[req],
                        "substantive": int(side["substantive"])
                        if side
                        else int(r["changed"]),
                        "level": side["qualification"]["level"] if side else 0,
                        "cost": side["cost"] if side else None,
                    }
                )
            z = {"cohort": name, "family": k} | funnel(x["preview"])
            sub.append(z)
            funnels.append(z)
        for f in (p / "cache").glob("*.json"):
            r = read(f)
            assert r["key"] == f.stem and f.stem in receipts.keys() | consumed
            usage.append(
                {
                    "cohort": name,
                    "kind": r["kind"],
                    "input": r["usage"]["prompt_tokens"],
                    "output": r["usage"]["completion_tokens"],
                    "seconds": r["elapsed"],
                    "invalid": int(r["finish"] != "stop"),
                }
            )
        s = [r for r in all_rows if r["cohort"] == name]
        summaries[name] = {
            "n": len(docs),
            "secondary": stats["secondary"],
            "scores": len(s),
            "unique_answers": len(receipts),
            "answer_failures": len({r["request_id"] for r in s if not r["parsed"]}),
            "changed": sum(z["changed"] for z in sub),
            "substantive": sum(z["chosen_substantive"] for z in sub),
            "choices": dict(Counter(z["choice"] for z in sub)),
        }
        for cap in ("edits", "substantive"):
            for j in (1, 2, 3):
                summaries[name][f"{cap}_{j}"] = sum(z[cap] >= j for z in sub)
    effects, caps = aggregate(all_rows)
    usage_rows = []
    for key, g in groupby(
        sorted(usage, key=lambda r: (r["cohort"], r["kind"])),
        key=lambda r: (r["cohort"], r["kind"]),
    ):
        group = list(g)
        usage_rows.append(
            {
                "cohort": key[0],
                "kind": key[1],
                "calls": len(group),
                "input": sum(r["input"] for r in group),
                "output": sum(r["output"] for r in group),
                "seconds": round(sum(r["seconds"] for r in group), 3),
                "invalid": sum(r["invalid"] for r in group),
            }
        )
    mde = next(
        x / 10000 for x in range(1, 1308) if power(200, 34 / 260, x / 10000) >= 0.8
    )
    primary = next(
        r
        for r in effects
        if (r["cohort"], r["role"], r["arm"], r["metric"])
        == ("natural", 0, "B1", "adopted")
    )
    for n, s in summaries.items():
        s["primary_arms"] = {
            r["arm"]: sum(
                int(r["adopted"])
                for r in all_rows
                if r["cohort"] == n and r["role"] == 0 and r["arm"] == a
            )
            for a in ("B0", "B1", "B3", "B8", "R1", "rawGEO")
            for r in [{"arm": a}]
        }
    result = {
        "cohorts": summaries,
        "primary": primary,
        "superiority": primary["pp"] > 0 and primary["p"] < 0.05,
        "historical_discordance": 34 / 260,
        "planning_mde_pp": 100 * mde,
        "usage": usage_rows,
    }
    for name, rows in [
        ("scores", all_rows),
        ("effects", effects),
        ("oracle", caps),
        ("funnel", funnels),
        ("cost", usage_rows),
    ]:
        write(out / ("fix09-" + name + ".csv"), rows)
    (out / "fix09-summary.json").write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    print(json.dumps(result, ensure_ascii=False))


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
