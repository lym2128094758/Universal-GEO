"""Recompute explanatory contrasts from public rows. Never used by the selector."""

import sys
from collections import Counter, defaultdict
from math import comb
from pathlib import Path

from scripts.bt_history import table, write


def pairs(rows):
    by = defaultdict(dict)
    for r in rows:
        if r["role"] != "0" or r.get("model", "qwen25_15b") != "qwen25_15b":
            continue
        k = r["family"]
        if r["arm"] in by[k]:
            raise ValueError("duplicate primary arm")
        by[k][r["arm"]] = r
    return by


def delta(a, b, field):
    return int(a[field]) - int(b[field])


def classify(base):
    reasons = {r["family"]: r["reason"] for r in table(base / "families.csv")}
    rows = pairs(table(base.parent / "engine-v3-c/scores.csv"))
    if set(rows) != set(reasons) or len(rows) != 180:
        raise ValueError("incomplete V3")
    cases = []
    for k, vs in sorted(rows.items()):
        a, b = vs["A3"], vs["A0"]
        if reasons[k] != "edit" and any(
            delta(vs["V3"], b, m) for m in ("correct", "adopted", "parsed", "changed")
        ):
            raise ValueError("unmatched original")
        dc, da = delta(a, b, "correct"), delta(a, b, "adopted")
        cases.append(
            {
                "family": k,
                "decision": reasons[k],
                "changed": a["changed"],
                "dc": dc,
                "da": da,
                "both": int(a["parsed"] == b["parsed"] == "1"),
                "net": dc + da,
            }
        )
    return cases


def compare(base):
    trials = pairs(table(base / "qwen25_15b-scores.csv"))
    if len(trials) != 204:
        raise ValueError("incomplete primary")
    rows = []
    for a, b in [
        ("A3", "A0"),
        ("rawA3", "rawGEO"),
        ("A3", "rawGEO"),
        ("A3", "A7"),
        ("A3", "V3"),
        ("common-rawA3", "common-rawGEO"),
    ]:
        for metric in ["hit", "fixed_hit", "correct", "adopted", "parsed"]:
            counts = Counter(delta(x[a], x[b], metric) for x in trials.values())
            if not set(counts) <= {-1, 0, 1}:
                raise ValueError("invalid outcome")
            w, l = counts[1], counts[-1]
            p = min(
                1, 2 * sum(comb(w + l, i) for i in range(min(w, l) + 1)) / 2 ** (w + l)
            )
            rows.append(
                {
                    "left": a,
                    "right": b,
                    "metric": metric,
                    "n": len(trials),
                    "win": w,
                    "loss": l,
                    "tie": counts[0],
                    "difference": (w - l) / len(trials),
                    "unadjusted_p": p,
                }
            )
    return rows


def pathway(base):
    trials = pairs(table(base / "qwen25_15b-scores.csv"))
    events = Counter()
    for x in trials.values():
        a, b = x["A3"], x["A0"]
        events[
            tuple(delta(a, b, m) for m in ["hit", "correct", "adopted", "parsed"])
        ] += 1
    return [
        {"hit": h, "correct": c, "adopted": u, "parsed": p, "n": n}
        for (h, c, u, p), n in sorted(events.items())
    ]


def run(base, dest):
    cases = classify(base)
    write(dest / "retention.csv", cases)
    write(dest / "contrasts.csv", compare(base))
    write(dest / "primary-pathways.csv", pathway(base))
    print(Counter((x["decision"], x["net"]) for x in cases))


if __name__ == "__main__":
    run(Path(sys.argv[1]), Path(sys.argv[2]))
