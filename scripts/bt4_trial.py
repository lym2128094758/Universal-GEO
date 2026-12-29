"""Paired ten-arm ITT audit. Only original questions are visible to decisions."""

import sys
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.stats import binomtest

from geo.studio.bt3_engine import preview
from geo.studio.bt4_edits import generate
from geo.studio.bt4_plan import plan
from geo.studio.bt4_routing import route
from geo.studio.bt4_semantics import analyze
from geo.studio.core002_patch import check
from geo.studio.fix001_select import select
from scripts.bt4_understanding import write_csv
from scripts.rd2_audit225 import read, store
from scripts.rd3_runner import file_hash, freeze


def evidence(s, qs):
    return [int(x["complete_proof"]) for x in analyze(s, qs)["bindings"]]


def compare(d, f, legacy):
    k = d["id"]
    s = d["text"]
    qs = d["questions"]
    pool = legacy["candidates"]
    lookup = {r["id"]: r for r in pool}
    base = evidence(s, qs)

    def old(r):
        return (
            r["text"],
            r["qualification"]["recommend"]
            and r["eligible"]
            and r["wp13"]
            and r["proof"]["state"] == "AUTO_PASS"
            and r["gate"] == "PASS",
            r["operation"],
        )

    noop = (s, True, "ORIGINAL")
    splits = [
        r
        for r in pool
        if r["operation"] in ("seam", "bind_block") and old(r)[1] and r["text"] != s
    ]
    lowest = (
        old(min(splits, key=lambda x: (x["cost"], x["id"])))
        if splits
        else (s, False, "NO_ELIGIBLE_LAYOUT")
    )
    det = generate(s, qs)
    preferred = next(
        (r for r in det[1:] if r["eligible"]), det[1] if len(det) > 1 else None
    )
    auto = plan(s, qs, strategy="single")
    multi = plan(s, qs, strategy="beam", rounds=3)
    arms = {
        "G00": noop,
        "G03": old(lookup["E06"]) if "E06" in lookup else (s, False, "NO_SLOT"),
        "G04": lowest,
        "G05": old(lookup[legacy["selected_id"]]),
        "G06": (preferred["text"], preferred["eligible"], preferred["mechanism"])
        if preferred
        else (s, False, "NO_PROVED_EDIT"),
        "G08": (auto["final"], auto["changed"], "single"),
        "G09": (multi["final"], multi["changed"], "beam"),
        "B9": old(lookup[select(legacy)[0]["B9"]]),
    }
    for arm in ("G01", "G02", "G07"):
        p = f["11"] / f"{k}-{arm}.json"
        if k.startswith("N") and int(k[1:]) > 12:
            arms[arm] = (s, False, "NOT_RUN")
        else:
            r = read(p)
            assert r["arm"] == arm and r["id"] == k
            if "text" in r:
                a, b = r["scope"]
                assert s[:a] + r["replacement"] + s[b:] == r["text"]
            arms[arm] = (r.get("text", s), r["status"] == "CHANGED", r["status"])
    records = []
    for arm, (t, qualified, method) in sorted(arms.items()):
        changed = t != s
        if changed:
            safety = route(s, t, () if method in ("seam", "bind_block") else qs)
            gate, reason, wp = check(s, t, qs)
            accepted = bool(
                qualified
                and safety["state"] == "AUTO_PASS"
                and gate == "PASS"
                and wp == "PASS"
            )
            state = safety["state"]
        else:
            accepted = False
            gate = wp = state = "NOT_APPLICABLE"
            reason = method
        retained = t if accepted else s
        raw = evidence(t, qs) if changed else base
        after = raw if accepted else base
        records.append(
            {
                "id": k,
                "arm": arm,
                "method": method,
                "opportunity": len(det) > 1,
                "eligible_pool": any(x["eligible"] for x in det[1:]),
                "produced": changed,
                "arm_qualified": bool(
                    qualified and changed and arm not in ("G01", "G02", "G07")
                ),
                "gate": gate,
                "wp": wp,
                "route": state,
                "retained": accepted,
                "before": sum(base),
                "raw_proof": sum(raw),
                "after": sum(after),
                "primary": after[0] - base[0],
                "secondary": after[1] - base[1],
                "worst": min(x - y for x, y in zip(after, base, strict=True)),
                "strict_citation": None,
                "text": t,
                "final": retained,
                "reason": reason,
            }
        )
    return {
        "id": k,
        "original": s,
        "questions": qs,
        "rows": records,
        "pool": det,
        "multistep": multi,
    }


def stats(rows, seed):
    summary = []
    rng = np.random.default_rng(seed)
    for arm in sorted({r["arm"] for r in rows}):
        group = [r for r in rows if r["arm"] == arm]
        assert len(group) == len({r["id"] for r in group}) == 100
        delta = np.asarray([r["after"] - r["before"] for r in group])
        lo, hi = np.quantile(
            rng.choice(delta, (10000, 100)).mean(axis=1), [0.025, 0.975]
        )
        win = int((delta > 0).sum())
        loss = int((delta < 0).sum())
        base = sum(r["before"] for r in group)
        summary.append(
            dict(
                arm=arm,
                n=100,
                not_run=sum(r["method"] == "NOT_RUN" for r in group),
                **{
                    k: sum(int(r[k]) for r in group)
                    for k in (
                        "opportunity",
                        "eligible_pool",
                        "produced",
                        "arm_qualified",
                        "retained",
                        "before",
                        "after",
                    )
                },
                win=win,
                loss=loss,
                tie=100 - win - loss,
                difference=float(delta.mean()),
                relative=float(delta.sum() / base) if base else None,
                ci_low=float(lo),
                ci_high=float(hi),
                p=binomtest(win, win + loss).pvalue if win + loss else 1.0,
                holm=None,
            )
        )
    comparisons = sorted(
        [x for x in summary if x["arm"] not in ("G00", "B9")], key=lambda r: r["p"]
    )
    last = 0
    for i, x in enumerate(comparisons):
        last = max(last, min(1, (len(comparisons) - i) * x["p"]))
        x["holm"] = last
    return summary


def run(o, hist=False):
    f = {p.name[:2]: p for p in o.glob("??_*") if p.is_dir()}
    hub = Path("research/review/core-breakthrough004")
    folder = f["18"] / ("dev-v2" if hist else "independent-v2")
    folder.mkdir(exist_ok=True)
    protocol = read(f["10"] / "protocol.json")
    data = f["31"] / ("history.json" if hist else "external.json")
    if not hist:
        assert file_hash(data) == protocol["source"]
    docs = read(data)[: 48 if hist else 100]
    files = [
        Path("src/geo/studio") / ("bt4_" + n + ".py")
        for n in ("routing", "semantics", "edits", "proof", "plan")
    ] + [Path(__file__)]
    freeze(
        folder,
        {
            "trial-config.json": {
                "files": {p.name: file_hash(p) for p in files},
                "data": file_hash(data),
                "protocol": protocol,
                "implementation": "Original fallback. E06 common; cheapest eligible seam or bind_block before substantive ranking; BT003.5; deterministic first qualified; single/beam3; model first12. B9 supplemental. All changes require route and independent legacy pass. Only primary original proof counts are scored.",
            }
        },
    )
    rows = []
    for d in docs:
        k = d["id"]
        dest = folder / (k + ".json")
        if not dest.exists():
            if hist:
                legacy = read(
                    next(
                        (o.parent / "GEO-CORE-BREAKTHROUGH-003").glob(
                            "11_*/v5/" + k + ".json"
                        )
                    )
                )
            else:
                legacy = preview(
                    d["text"], d["questions"], article_id=k, as_of="2026-12-29"
                )
            assert (
                legacy["original"] == d["text"]
                and legacy["questions"] == d["questions"]
            )
            store(dest, compare(d, f, legacy))
        rows.extend(
            {
                key: val
                for key, val in r.items()
                if key not in ("text", "final", "reason")
            }
            for r in read(dest)["rows"]
        )
        print(k, flush=True)
    prefix = "dev" if hist else "trial"
    write_csv(hub / (prefix + "-arms.csv"), rows)
    write_csv(folder / "arms.csv", rows)
    if not hist:
        summary = stats(rows, protocol["seed"])
        write_csv(hub / "trial-summary.csv", summary)
        write_csv(folder / "summary.csv", summary)
    print(Counter((x["arm"], x["route"]) for x in rows))


if __name__ == "__main__":
    run(Path(sys.argv[1]), len(sys.argv) > 2)
