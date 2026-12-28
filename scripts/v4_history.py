"""Trace historical retrieval rows to actual before/after bodies, keeping them local."""

import sys
from collections import Counter, defaultdict
from pathlib import Path

from scripts.bt_history import read, table
from scripts.engine_v2_width import write
from scripts.rd3_runner import freeze


def body_outcomes(root):
    folders = {
        "002": next(root.glob("02_*/真实请求")),
        "003": next(root.glob("09_*/live")),
        "joint": next(root.glob("15_*/live")),
    }
    versions = {}
    for pilot, p in folders.items():
        for f in sorted(p.glob("*/*/result*.json")):
            direct = f.with_name("result.json")
            if f.name != "result.json" and direct.exists():
                continue
            if f.name not in {"result.json", "result.provider-429.json"}:
                continue
            k = f.parent.parent.name
            q = f.parent.name if pilot == "002" else "*"
            g = read(f)["arms"]
            source = g["A"]["retained"]
            for a, x in g.items():
                if a == "A":
                    continue
                key = pilot, k, q, a
                if key in versions:
                    raise ValueError("ambiguous source")
                versions[key] = (source, x)
    checked = set()
    for r in table(root / "experiment_results.csv"):
        if r["arm"] == "A":
            continue
        key = (
            r["pilot"],
            r["family"],
            r["query"] if r["pilot"] == "002" else "*",
            r["arm"],
        )
        before, item = versions[key]
        after = item["retained"]
        if (str(before == after), str(len(after)), item["status"]) != (
            r["retained_original"],
            r["delivered_chars"],
            r["status"],
        ):
            raise ValueError("report/body mismatch")
        checked.add(key)
    if set(versions) != checked:
        raise ValueError("unmatched body")
    return versions


def classify(original, new, identical):
    if original in ("", None) or new in ("", None):
        return "missing", None
    b, a = float(original), float(new)
    if not (0 <= b <= 1 and 0 <= a <= 1):
        raise ValueError("coverage")
    if identical and a != b:
        raise ValueError("unchanged text with inconsistent retrieval")
    if a != b:
        return ("gain" if a > b else "loss"), a - b
    if identical:
        return "identical", 0.0
    if a == 1:
        return "ceiling", 0.0
    if a == 0:
        return "floor", 0.0
    return "interior_tie", 0.0


def run(base, out):
    root = base / "GEO-MODEL-002-R2-HOTFIX"
    out.mkdir(parents=True, exist_ok=True)
    versions = body_outcomes(root)
    prior = next(base.glob("GEO-ENGINE-V3/14_*/history-layer2.csv"))
    identity = (
        "pilot",
        "family",
        "query",
        "protocol",
        "ranker",
        "budget",
        "split",
        "artifact",
        "arm",
    )
    archived = {tuple(r[k] for k in identity): r["delta"] for r in table(prior)}
    if len(archived) != 56610:
        raise ValueError("cohort")
    controls = {}
    detailed = []
    summary = defaultdict(Counter)
    fields = ("pilot", "family", "query_id", "population", "ranker", "budget", "split")
    seen = set()
    for r in table(next(root.glob("13_*/observations.csv"))):
        k = tuple(r[f] for f in fields)
        if r["arm"] == "A":
            if k in controls:
                raise ValueError("duplicate control")
            controls[k] = r["necessary_fact_coverage"]
            continue
        pilot, family, q, pop, _, _, _ = k
        arm = r["arm"]
        key = (
            "joint" if arm.startswith("J") else pilot,
            family,
            q if pilot == "002" else "*",
            arm.removeprefix("J"),
        )
        original, item = versions[key]
        name = r["artifact"]
        v = item["retained" if name == "delivered" else "raw"]
        if not v:
            raise ValueError("no version")
        same = original == v
        b, a = controls[k], r["necessary_fact_coverage"]
        label, delta = classify(b, a, same)
        row = k + (name, arm)
        if (
            row in seen
            or row not in archived
            or delta != (float(archived[row]) if archived[row] else None)
        ):
            raise ValueError("unmatched pair")
        seen.add(row)
        flags = {
            "unchanged": int(same),
            "failure": int(item["status"] == "FAILED"),
            "reverted": int(
                name == "delivered"
                and same
                and bool(item.get("raw"))
                and item["raw"] != v
            ),
            "missing_gold_chunk": int(r["gold_chunk_count"] == "0"),
            "authorized_only": int(pop == "AUTHORIZED_ONLY"),
            "same_ceiling": int(same and delta is not None and float(b) == 1),
            "same_floor": int(same and delta is not None and float(b) == 0),
        }
        detailed.append(
            {
                **dict(zip(identity, row, strict=True)),
                "original": b,
                "new": a,
                "delta": delta,
                "category": label,
                "status": item["status"],
                **flags,
            }
        )
        for group in [(pilot, pop, name, arm), ("all", "all", "all", "all")]:
            summary[group].update({"n": 1, label: 1, **flags})
    if seen != set(archived):
        raise ValueError("missing pairs")
    keys = [
        "n",
        "identical",
        "ceiling",
        "floor",
        "interior_tie",
        "gain",
        "loss",
        "missing",
        *flags,
    ]
    agg = [
        dict(
            pilot=g[0],
            population=g[1],
            artifact=g[2],
            arm=g[3],
            **{k: c[k] for k in keys},
        )
        for g, c in sorted(summary.items())
    ]
    write(out / "v4-history.csv", agg)
    write(out / "pairs-local.csv", detailed)
    calls = [
        r
        for r in table(root / "model_usage.csv")
        if r["pilot"] in {"002", "003", "joint"}
    ]
    extras = {
        "pair_rows": len(detailed),
        "unique_controls": len(controls),
        "body_pairs": len(versions),
        "calls": len(calls),
        "attempts_by_outcome": dict(Counter(r["outcome"] for r in calls)),
        "distinct_call_ids": len({r["call_id"] for r in calls}),
        "distinct_traces": len({r["trace"] for r in calls}),
        "duplicate_prompt_count": None,
        "answer_observations": None,
        "eligible_to_train": 0,
        "models": sorted({r["model"] for r in calls}),
    }
    freeze(out, {"v4-provenance.json": extras})
    print(agg[-1], extras)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
