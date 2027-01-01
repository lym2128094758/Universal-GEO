"""Recompute endpoints from anonymous ledgers, standard library only."""

import argparse
import csv
import hashlib
import itertools
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "research/results/core-research013"
PRE = OUT.parent / "core-research012"
NA = "UNKNOWN"
AUX = ["match", "valid", "share", "chars", "target_cited", "target_located"]


def check(ok, msg):
    if not ok:
        raise ValueError(msg)


def read(p):
    with p.open(encoding="utf8", newline="") as f:
        return list(csv.DictReader(f))


def mean(xs):
    xs = [x for x in xs if x != NA]
    return fmean(xs) if xs else NA


def diff(t, b):
    return float(t) - float(b) if NA not in (t, b) else NA


def bounds(t, b):
    return (
        int(t if t != NA else 0) - int(b if b != NA else 1),
        int(t if t != NA else 1) - int(b if b != NA else 0),
    )


def groups(rows, fields):
    out = defaultdict(list)
    for r in rows:
        out[tuple(r[f] for f in fields.split())].append(r)
    return out


def sign(x):
    return "?" if x == NA else "+" if x > 0 else "-" if x < 0 else "="


def by_family(pairs):
    result = {}
    for (k,), rs in groups(pairs, "family").items():
        bodies = groups(rs, "body")
        check(
            all(sorted(r["q"] for r in rr) == ["1", "2"] for rr in bodies.values()),
            "missing slot",
        )
        full = [rr for rr in bodies.values() if all(r["gain"] != NA for r in rr)]
        scores = [mean(r["gain"] for r in rr) for rr in full]
        structures = defaultdict(list)
        for rr, x in zip(full, scores, strict=True):
            structures[rr[0]["structure"]].append(x)
        outcome = ["".join(sign(r["gain"]) for r in rr) for rr in bodies.values()]
        result[k] = {
            "bodies": len(bodies),
            "complete_bodies": len(full),
            "complete_pairs": sum(r["gain"] != NA for r in rs),
            "gain": mean(scores),
            "lower": mean(r["lower"] for r in rs),
            "upper": mean(r["upper"] for r in rs),
            "structure": mean(mean(v) for v in structures.values()),
            "questions": dict(Counter(sign(r["gain"]) for r in rs)),
            "body_sign": dict(Counter(sign(x) for x in scores)),
            "joint": dict(Counter(outcome)),
            "either_harmed": sum("-" in v for v in outcome),
            "both_harmed": outcome.count("--"),
            "original": mean(float(r["baseline"]) for rr in full for r in rr),
            "edited": mean(float(r["strict"]) for rr in full for r in rr),
            **{n: mean(mean(r[n] for r in rr) for rr in full) for n in AUX},
            **{
                n: mean(int(r[n]) for r in rs)
                for n in ("direct", "anchor_after", "comp_changed", "changed")
            },
        }
    return result


def summary(pairs):
    families = by_family(pairs)
    return {
        "families": families,
        "equal_family": {
            n: mean(r[n] for r in families.values())
            for n in (
                "original",
                "edited",
                "gain",
                "lower",
                "upper",
                "structure",
                "direct",
                "anchor_after",
                "comp_changed",
                "changed",
                *AUX,
            )
        },
        "without_R090": mean(r["gain"] for k, r in families.items() if k != "R090"),
        "pairs": len(pairs),
        "complete": sum(r["gain"] != NA for r in pairs),
        "visible": sum(int(r["direct"]) for r in pairs),
        "intact": sum(int(r["anchor_after"]) for r in pairs),
        "direct_by_gain": dict(Counter(r["direct"] + sign(r["gain"]) for r in pairs)),
        "scope_change_by_gain": dict(
            Counter(
                str(int(r["anchor_after"]) - int(r["anchor_before"]))
                + ":"
                + sign(r["gain"])
                for r in pairs
            )
        ),
    }


def comparison(rows):
    c = []
    spans = set()
    for (k, arm, q), rr in groups(rows, "family arm q").items():
        for x, y in itertools.combinations(rr, 2):
            if (x["start"], x["end"]) != (y["start"], y["end"]):
                if x["parent"] != y["parent"] and x["direct"] == y["direct"] == "1":
                    spans.add((k, arm, q))
                continue

            def location(r):
                return {"R-A": "end", "G-A": "front"}.get(r["mapping"], "inline")

            prefix = x["structure"] == y["structure"]
            moved = location(x) != location(y)
            c.append(
                {
                    "family": k,
                    "arm": arm,
                    "q": q,
                    "left": x["body"],
                    "right": y["body"],
                    "prefix_only": int(prefix),
                    "position": int(moved),
                    "format": int(not prefix and not moved),
                    "cut": int("0" in (x["anchor_after"], y["anchor_after"])),
                    "competition": int(x["competition"] != y["competition"]),
                    "both_direct": int(x["direct"] == y["direct"] == "1"),
                    "strict_delta": diff(y["strict"], x["strict"]),
                }
            )
    return c, {arm: sum(a == arm for _, a, _ in spans) for arm in "AB"}


def derive(rows):
    pairs = []
    for (_, arm, _), rs in groups(rows, "family arm q").items():
        b = rs[0]
        check(
            b["body"] == "O"
            and len(rs) > 1
            and len(rs) == len({r["body"] for r in rs}),
            "controls",
        )
        for r in rs:
            check(
                r["q"] in ("1", "2")
                and (r["strict"] in ("0", "1")) == (r["status"] == "complete"),
                "status",
            )
            if arm == "A":
                check(
                    r["sources"] == "5"
                    and r["numbers"] == b["numbers"]
                    and r["competition"] == b["competition"]
                    and max(map(int, r["source_tokens"].split("|"))) <= 256,
                    "fixed sources",
                )
            else:
                check(
                    arm == "B" and int(r["used"]) <= 256 and int(r["sources"]) <= 5,
                    "natural",
                )
            if r["status"] == "complete":
                check(
                    int(r["strict"])
                    == int(
                        all(
                            r[n] == "1"
                            for n in ("match", "valid", "target_located", "ref_link")
                        )
                    ),
                    "strict",
                )
            if r is b:
                continue
            check(
                (r["competition"] != b["competition"]) == bool(int(r["comp_changed"])),
                "comp",
            )
            lo, hi = bounds(r["strict"], b["strict"])
            pairs.append(
                {
                    **{
                        n: r[n]
                        for n in [
                            "family",
                            "arm",
                            "q",
                            "body",
                            "structure",
                            "mapping",
                            "parent",
                            "start",
                            "end",
                            "direct",
                            "anchor_before",
                            "anchor_after",
                            "comp_changed",
                            "changed",
                            "strict",
                        ]
                    },
                    "baseline": b["strict"],
                    "gain": diff(r["strict"], b["strict"]),
                    "lower": lo,
                    "upper": hi,
                    "proxy_delta": int(r["anchor_after"]) - int(r["anchor_before"]),
                    **{n: diff(r[n], b[n]) for n in AUX},
                }
            )
    c, span = comparison([r for r in rows if r["body"] != "O"])
    stats = {a: summary([r for r in pairs if r["arm"] == a]) for a in "AB"}
    stats.update(
        slots=len(rows),
        complete=sum(r["status"] == "complete" for r in rows),
        calls=sum(r["reuse"] == "0" for r in rows),
        origins=dict(Counter(r["origin"] for r in rows)),
        different_span_direct_family_questions=span,
        expression_pairs=len(c),
    )
    return pairs, c, stats


def emit(path, rows, write):
    if write:
        with path.open("w", encoding="utf8", newline="") as f:
            if rows:
                w = csv.DictWriter(f, list(rows[0]), lineterminator="\n")
                w.writeheader()
                w.writerows(rows)
    check(read(path) == [{k: str(v) for k, v in r.items()} for r in rows], path.name)


def verify(batch, write=False):
    lock = json.loads((OUT / (batch + "-lock.json")).read_text(encoding="utf8"))
    for n, h in lock["files"].items():
        check(
            list(
                hashlib.sha256((ROOT / n).read_bytes().replace(b"\r\n", b"\n")).digest()
            )
            == h,
            n,
        )
    rows = read(OUT / (batch + "-scores.csv"))
    check(lock["cap"] == 600 and len(rows) == len(lock["plan"]), "length")
    for r, z in zip(rows, lock["plan"], strict=True):
        check(all(r[k] == str(v) for k, v in z.items()), "plan")
    if batch == "first":
        cohort = defaultdict(list)
        for r in read(PRE / "offers.csv"):
            if (
                r["version"] in ("L", "E", "R", "F", "G")
                and r["gate"] == "1"
                and r["quality"] == r["shadow"] == "PASS"
            ):
                cohort[r["family"], r["body"]].append(r["version"] + "-" + r["op"])
        actual = {
            (r["family"], r["body"]): r["mapping"].split("|")
            for r in rows
            if r["body"] != "O"
        }
        check(actual == cohort and len(cohort) == 20 and len(rows) == 92, "enrollment")
    check(
        len({(r["family"], r["body"], r["arm"], r["q"]) for r in rows}) == len(rows),
        "duplicate",
    )
    check(
        all(
            {(r["arm"], r["q"]) for r in rs} == set(itertools.product("AB", "12"))
            for rs in groups(rows, "family body").values()
        ),
        "incomplete design",
    )
    pairs, c, stats = derive(rows)
    emit(OUT / (batch + "-matrix.csv"), pairs, write)
    emit(OUT / (batch + "-expressions.csv"), c, write)
    path = OUT / (batch + "-summary.json")
    if write:
        path.write_text(
            json.dumps(stats, indent=2) + "\n", encoding="utf8", newline="\n"
        )
    check(json.loads(path.read_text(encoding="utf8")) == stats, "stats")
    print(
        batch,
        stats["calls"],
        stats["complete"],
        {a: stats[a]["equal_family"]["gain"] for a in "AB"},
    )
    return stats


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--export", action="store_true")
    args = p.parse_args()
    used = 0
    for batch in ("first", "second"):
        if batch == "first" or (OUT / "second-scores.csv").exists():
            used += verify(batch, args.export)["calls"]
    check(used <= 600, "over budget")
