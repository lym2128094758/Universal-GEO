"""Additional post-collection checks, without opening a model or any raw source."""

import argparse
import itertools
import json
import sys
from collections import Counter
from pathlib import Path

if __package__:
    from scripts.geo013_verify import OUT, PRE, check, emit, groups, read, verify
else:
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    from geo013_verify import OUT, PRE, check, emit, groups, read, verify


def conflicts():
    rows = read(OUT / "conflicts.csv")
    old = [
        r
        for r in read(PRE / "offers.csv")
        if r["version"] in ("L", "E", "R", "F", "G")
        and r["shadow"] == "PASS"
        and r["gate"] == "0"
    ]
    keys = ["family", "body", "version", "op", "parent", "start", "end", "reasons"]
    check(
        len(rows) == len(old) == 906
        and all(
            all(r[n] == o[n] for n in keys) for r, o in zip(rows, old, strict=True)
        ),
        "conflict join",
    )
    flags = ["DEPENDENCY", "WHOLE_VETO", "PRIOR_DENIAL", "FACT", "RISK_DELTA"]
    for r in rows:
        check(
            r["semantic_gold"] == "UNKNOWN" and int(r["unmapped"]) == 0,
            "gold or mapping",
        )
        check(
            ("DEPENDENCY" in r["reasons"].split("|"))
            == bool(int(r["persisted"]) + int(r["new"])),
            "dependency",
        )
        check(
            ("RISK_DELTA" in r["reasons"].split("|")) == bool(int(r["risk_delta"])),
            "risk",
        )
    return {
        "slots": len(rows),
        "distinct": {
            k: len(groups(rows, k))
            for k in (
                "family",
                "family body",
                "family parent",
                "family start end",
                "family parent start end",
                "family body parent start end",
            )
        },
        "reasons": dict(Counter(x for r in rows for x in r["reasons"].split("|"))),
        "intersections": {
            " & ".join(terms): sum(
                set(terms) <= set(r["reasons"].split("|")) for r in rows
            )
            for size in range(2, 6)
            for terms in itertools.combinations(flags, size)
        },
        "origin": dict(
            Counter(
                ("old" if int(r["persisted"]) else "")
                + ("+new" if int(r["new"]) else "")
                or "none"
                for r in rows
            )
        ),
        "slots_with_signal": {
            n: sum(int(r[n]) > 0 for r in rows)
            for n in list(rows[0])[8:-3] + ["conservative"]
        },
        "closure": dict(Counter(r["closure"] for r in rows)),
    }


def compare(candidates, replay):
    kept = [
        r
        for r in candidates
        if r["quality"] in ("1", "PASS")
        and r["gate"] == "1"
        and r["shadow"] == "PASS"
        and r.get("novel", "1") == "1"
    ]
    subset = {x["body"]: x for x in kept}
    check(
        all(
            any(r["body"] == x["body"] and r["family"] == x["family"] for r in replay)
            for x in kept
        ),
        "missing replay",
    )
    paired = {(r["body"], r["q"]): r for r in replay}

    def pair(x, y):
        return x["parent"] != y["parent"] and x.get("structure", x["body"]) != y.get(
            "structure", y["body"]
        )

    def different(x, y):
        return (x["start"], x["end"]) != (y["start"], y["end"])

    def visible(x, y):
        return all(
            all(
                paired[r["body"], q]["direct"]
                == paired[r["body"], q]["anchor_after"]
                == "1"
                for r in (x, y)
            )
            and paired[x["body"], q]["input"] != paired[y["body"], q]["input"]
            for q in "12"
        )

    def seen(x, key):
        return all(paired[x["body"], q][key] == "1" for q in "12")

    pairs = [
        (x, y) for x, y in itertools.combinations(subset.values(), 2) if pair(x, y)
    ]
    return {
        "generated": len(candidates),
        "gate": sum(r["gate"] == "1" for r in candidates),
        "shadow": sum(r["shadow"] == "PASS" for r in candidates),
        "joint": sum(r["gate"] == "1" and r["shadow"] == "PASS" for r in candidates),
        "bodies": len(subset),
        "qualified": int(bool(kept)),
        "dual": int(bool(pairs)),
        "different": int(any(different(x, y) for x, y in pairs)),
        "direct": int(any(seen(x, "direct") for x in kept)),
        "intact": int(any(seen(x, "anchor_after") for x in kept)),
        "effective": int(any(seen(x, "effective") for x in kept)),
        "dual_visible": int(any(visible(x, y) for x, y in pairs)),
        "different_visible": int(
            any(different(x, y) and visible(x, y) for x, y in pairs)
        ),
    }


def screen(write):
    old = [
        r
        for r in read(PRE / "offers.csv")
        if r["version"] in ("L", "E", "R", "F", "G") and r["generated"] == "1"
    ]
    new = read(OUT / "expansion.csv")
    panel = read(OUT / "bindings.csv")
    check(
        len(panel) == len(groups(panel, "family")) == 160
        and [int(x["order"]) for x in panel] == list(range(1, 161)),
        "panel",
    )
    for r in new:
        ok = r["gate"] == r["novel"] == r["quality"] == "1" and r["shadow"] == "PASS"
        check(
            ok == (r["qualified"] == "1")
            and (r["gate"] == "1") == (r["reasons"] == "PASS"),
            "qualification",
        )
    original = [
        r for r in read(PRE / "replay.csv") if r["version"] in ("L", "E", "R", "F", "G")
    ]
    replay = read(OUT / "expansion-replay.csv")
    check(
        {
            (r["family"], r["body"], q)
            for r in new
            if r["qualified"] == "1"
            for q in "12"
        }
        == {(r["family"], r["body"], r["q"]) for r in replay},
        "coverage",
    )
    rows = []
    for name, rs, rp in [
        ("012", old, original),
        *((v, [r for r in new if r["version"] == v], replay) for v in "HJKM"),
        ("013", new, replay),
    ]:
        by = groups(rs, "family")
        for d in panel:
            k = d["family"]
            rows.append(
                {"family": k, "order": d["order"], "arm": name, **compare(by[k,], rp)}
            )
    emit(OUT / "families.csv", rows, write)
    totals = {}
    for (v,), rs in groups(rows, "arm").items():
        totals[v] = {n: sum(r[n] for r in rs) for n in list(rs[0])[3:]}
        totals[v].update(
            {
                n + "_families": sum(r[n] > 0 for r in rs)
                for n in ("generated", "gate", "shadow", "joint")
            }
        )
    fam = {
        v: {r["family"] for r in rows if r["qualified"] and r["arm"] == v}
        for v in ("012", "013")
    }
    check(len(old) == 1045 and totals["012"]["bodies"] == 20, "012")
    eligible = {
        r["body"]: r for r in new if r["qualified"] == "1" and int(r["order"]) <= 120
    }
    received = [r for r in read(OUT / "second-scores.csv") if r["body"] != "O"]
    check(set(eligible) == {r["body"] for r in received}, "all eligible")
    index = {(r["body"], r["q"]): r for r in replay}
    for r in received:
        check(
            all(
                r[n] == eligible[r["body"]][n]
                for n in ("family", "start", "end", "parent")
            ),
            "qualified identity",
        )
        if r["arm"] == "B":
            check(
                all(
                    r[n] == index[r["body"], r["q"]][n]
                    for n in (
                        "used",
                        "sources",
                        "direct",
                        "anchor_after",
                        "rank",
                        "present",
                    )
                ),
                "replay identity",
            )
    return {
        "arms": totals,
        "added": sorted(fam["013"] - fam["012"]),
        "retained": sorted(fam["013"] & fam["012"]),
        "previous_only": sorted(fam["012"] - fam["013"]),
        "bindings": {n: sum(int(r[n]) for r in panel) for n in list(panel[0])[3:]},
        "reasons": dict(Counter(x for r in new for x in r["reasons"].split("|"))),
        "shadow": dict(Counter(r["shadow"] for r in new)),
        "gate_blocked_shadow_pass": sum(
            r["gate"] == "0" and r["shadow"] == "PASS" for r in new
        ),
    }


def check_requests(batches):
    seen = {}
    sources = Counter()
    unique = set()
    calls = 0
    for r in batches:
        key = r["request"]
        first = key not in seen
        check(
            (r["reuse"] == "0") == (first and r["origin"] == "013"), "cache attribution"
        )
        if not first:
            check(
                all(
                    r[n] == seen[key][n]
                    for n in (
                        "family",
                        "q",
                        "arm",
                        "status",
                        "tokens",
                        "origin",
                        "match",
                        "valid",
                        "strict",
                        "chars",
                        "share",
                        "numbers",
                        "ids",
                    )
                ),
                "cache drift",
            )
        seen[key] = r
        if first and r["origin"] == "013":
            calls += 1
            unique.add(key)
        sources[r["origin"] if first else "duplicate"] += 1
    check(calls == len(unique) <= 600, "budget")
    return {
        "slots": len(batches),
        "distinct": len(seen),
        "counts": dict(sources),
        "calls": calls,
        "remaining": 600 - calls,
        "new_complete": sum(seen[k]["status"] == "complete" for k in unique),
        "new_tokens": sum(int(seen[k]["tokens"]) for k in unique),
    }


def support(scores):
    log = read(OUT / "resources.csv")
    attempts = check_requests(scores)
    check(
        len(log) == 2
        and int(log[-1]["cumulative_attempts"]) == attempts["calls"]
        and int(log[-1]["cumulative_complete"]) == attempts["new_complete"],
        "receipts",
    )
    check(
        all(
            min(int(r[k]) for k in ("project_free_bytes", "work_free_bytes"))
            > 5 * 2**30
            for r in log
        ),
        "space",
    )
    attacks = read(OUT / "mutations.csv")
    shadow = {
        (r["family"], r["body"])
        for r in read(OUT / "expansion.csv")
        if r["shadow"] == "PASS"
    }
    check(
        {(r["family"], r["body"]) for r in attacks} == shadow
        and all((r["detected"] == "1") == (r["observed"] != "PASS") for r in attacks),
        "stress",
    )
    return {
        "shadow_bodies": len(shadow),
        "mutations": len(attacks),
        "detected": sum(int(r["detected"]) for r in attacks),
        "types": dict(Counter(r["type"] for r in attacks)),
    }


def strategy_rows(batch):
    matrix = read(OUT / (batch + "-matrix.csv"))
    for (arm, parent), rs in groups(matrix, "arm parent").items():
        eligible = groups(rs, "family body")
        complete = [
            (key, rr)
            for key, rr in eligible.items()
            if all(r["gain"] != "UNKNOWN" for r in rr)
        ]
        families = {k[0] for k, _ in complete}
        outcomes = [sum(float(r["gain"]) for r in rr) / 2 for _, rr in complete]
        means = [
            sum(
                sum(float(r["gain"]) for r in rr) / 2 for k, rr in complete if k[0] == f
            )
            / sum(k[0] == f for k, _ in complete)
            for f in sorted(families)
        ]
        yield {
            "batch": batch,
            "arm": arm,
            "parent": parent,
            "families": len(families),
            "bodies": len(eligible),
            "complete": len(complete),
            "positive": sum(x > 0 for x in outcomes),
            "negative": sum(x < 0 for x in outcomes),
            "tied": outcomes.count(0),
            "gain": sum(means) / len(means) if means else "UNKNOWN",
        }


def run(write=False):
    scores = []
    joint = {}
    for batch in ("first", "second"):
        verify(batch)
        ledger = read(OUT / (batch + "-scores.csv"))
        scores.extend(ledger)
        c = read(OUT / (batch + "-expressions.csv"))
        for a in "AB":
            pairs = [r for r in c if r["arm"] == a]
            r = [x for x in ledger if x["arm"] == a and x["body"] != "O"]
            joint[batch + a] = {
                "expression_pairs": len(pairs),
                **{
                    n: sum(x[n] == "1" for x in pairs)
                    for n in (
                        "prefix_only",
                        "format",
                        "position",
                        "cut",
                        "competition",
                        "both_direct",
                    )
                },
                "other_owners_changed": sum(
                    x["other_owners_changed"] == "1" for x in r
                ),
                "truncated_target": sum(int(x["omitted_chars"]) > 0 for x in r)
                if a == "A"
                else "UNKNOWN",
                "nonzero_prefix": sum(
                    x["prefix_only"] == "1"
                    and x["strict_delta"] not in ("UNKNOWN", "0.0")
                    for x in pairs
                ),
            }
    emit(
        OUT / "strategies.csv",
        [*strategy_rows("first"), *strategy_rows("second")],
        write,
    )
    totals = {
        "stress": support(scores),
        "requests": check_requests(scores),
        "conflicts": conflicts(),
        "expansion": screen(write),
        "comparisons": joint,
    }
    path = OUT / "audit.json"
    if write:
        path.write_text(
            json.dumps(totals, indent=2) + "\n", encoding="utf8", newline="\n"
        )
    check(json.loads(path.read_text(encoding="utf8")) == totals, "summary")
    print(totals["requests"], totals["expansion"]["added"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--export", action="store_true")
    run(p.parse_args().export)
