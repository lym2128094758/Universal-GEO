"""Read-only historical parent contrasts from anonymous tables. No live data or model."""

import argparse
import csv
import io
import json
import re
from collections import Counter, defaultdict
from decimal import Decimal
from fractions import Fraction
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1] / "research/results"
OLD = ROOT / "geo001-round2"
OUT = ROOT / "core-research007"
NA = "UNKNOWN"
BASE = "ORIGINAL"
LEAD = "STR_CORE_0001"
SUMMARY = "STR_CORE_0002"
PARENTS = {BASE: BASE, "conclusion_lead": LEAD, "structured_summary": SUMMARY}
METRICS = ("answer_match", "citation_located", "source_target", "strict")
PAIRINGS = ((LEAD, BASE), (SUMMARY, BASE), (LEAD, SUMMARY))
SLOT = ("family", "ordinal")
ARM = ("family", "arm_id")


def require(ok, why):
    if not ok:
        raise ValueError(why)


def read(path):
    require(path.resolve() == path and path.is_relative_to(ROOT), "public paths only")
    with path.open(encoding="utf-8-sig", newline="") as f:
        src = csv.DictReader(f, strict=True)
        header = src.fieldnames
        require(header and len(set(header)) == len(header), "column drift")
        rows = list(src)
    require(
        all(None not in x and None not in x.values() for x in rows), "truncated row"
    )
    return rows


def keyed(rows, fields=SLOT):
    data = {}
    for r in rows:
        key = tuple(r[k] for k in fields)
        require(key not in data, "duplicate key")
        data[key] = r
    return data


def link(a, b, fields):
    require(all(a[f] == b[f] for f in fields), "observation mismatch")


def slot_join():
    paired = keyed(read(OLD / "paired.csv"))
    requests = keyed(read(OLD / "paired_requests.csv"))
    history = keyed(read(OUT / "history_observations.csv"))
    transfer = keyed(
        [x for x in read(OUT / "transfer_slots.csv") if x["question"] == "3"]
    )
    winners = keyed(read(OUT / "history_joined.csv"), ARM)
    rechecked = keyed(read(OLD / "rechecked.csv"), ARM)
    prior = keyed(read(OLD / "identities.csv"))
    eligible = {k for k, x in prior.items() if x["eligible"] == "1"}
    families = {fam for fam, _ in eligible}
    requested = eligible | {
        k for k, x in prior.items() if k[0] in families and x["method"] == BASE
    }
    require(
        len(prior) == 915
        and len(eligible) == 12
        and len(families) == 9
        and len(paired) == 21
        and paired.keys()
        == transfer.keys()
        == requests.keys()
        == requested
        <= history.keys(),
        "historical roster",
    )
    require(
        len(winners) == 640
        and winners.keys()
        == rechecked.keys()
        == {(f"R{i:03d}", arm) for i in range(1, 161) for arm in "ABCD"},
        "selection census",
    )
    chosen = defaultdict(list)
    for k, r in winners.items():
        link(r, rechecked[k], ("ordinal", "body_id", "method", "changed"))
        require(r["v2"] == "explicit-independent-seams-v2", "qualification version")
        if k[0] in families:
            key = (k[0], r["ordinal"])
            require(key in paired, "unobserved selection")
            link(
                r,
                history[key],
                (
                    "method",
                    "body_id",
                    "config",
                    "request",
                    "observation",
                    "source_map",
                    "reply",
                    "answer_match",
                    "citation_located",
                    "strict",
                ),
            )
            chosen[key].append(k[1])
    rows = []
    classes = {}
    for k, p in paired.items():
        t, o, m = transfer[k], history[k], prior[k]
        link(
            t,
            o,
            (
                "method",
                "request",
                "observation",
                "source_map",
                "used",
                "answer",
                "answer_match",
                "citation_located",
                "strict",
            ),
        )
        link(p, o, ("method", "answer_match", "citation_located", "strict"))
        require(
            o["reply"] == p["status"] == "complete"
            and t["scope"] == "OBSERVED_006"
            and o["config"] == "GEO006_GE02_256_answer-1_bt5.1_320"
            and o["used"] == p["context_tokens"]
            and t["body"] == o["body_id"] == "B" + m["body_id"]
            and m["method"] == p["method"]
            and p["method"] in PARENTS,
            "wrong version or body",
        )
        parent = PARENTS[p["method"]]
        require(
            (parent == BASE and k not in eligible)
            or (k in eligible and m["strategy"] == parent),
            "parent mismatch",
        )
        targets = [z.partition("=")[2] for z in t["source_map"].split("|")]
        resolved = t["resolved_chunk"]
        require(resolved == "UNRESOLVED" or resolved in targets, "unbound quote source")
        target = NA if resolved == "UNRESOLVED" else str(int(resolved.startswith("T")))
        require(
            p["source_target"] == target
            and p["source_resolved"] == str(int(target != NA))
            and all(
                p[n] in ("0", "1")
                for n in (
                    "answer_match",
                    "citation_located",
                    "quote_contains_reference",
                )
            )
            and p["strict"]
            == str(
                int(
                    all(
                        p[n] == "1" for n in (*METRICS[:-1], "quote_contains_reference")
                    )
                )
            ),
            "endpoint drift",
        )
        rc = requests[k]
        cls = (k[0], rc["request_class"])
        require(
            classes.setdefault(cls, o["request"]) == o["request"]
            and rc["same_as_original"] == str(int(rc["request_class"] == "0"))
            and (parent != BASE or rc["request_class"] == "0"),
            "request class",
        )
        rows.append(
            {
                "family": k[0],
                "ordinal": k[1],
                "parent": parent,
                "body": o["body_id"],
                "selected_by": "|".join(sorted(chosen[k])) or "NONE",
                "request": o["request"],
                "observation": o["observation"],
                "source_map": o["source_map"],
                "answer": o["answer"],
                "origin": p["origin"],
                "attempts": p["attempts"],
                "tokens": p["new_tokens"],
                "seconds": p["new_seconds"],
                **{f: p[f] for f in METRICS},
            }
        )
    require(len(classes) == len(set(classes.values())) == 18, "request alias collision")
    verify_slots(rows)
    return rows


def verify_slots(rows):
    keyed(rows)
    groups = defaultdict(list)
    requests = {}
    charged = set()
    observations = {}
    for r in rows:
        groups[r["family"]].append(r)
        sig = tuple(
            r[f]
            for f in (
                "family",
                "observation",
                "answer",
                "answer_match",
                "citation_located",
            )
        )
        require(
            requests.setdefault(r["request"], sig) == sig, "same request inconsistent"
        )
        require(
            observations.setdefault(r["observation"], r["request"]) == r["request"],
            "observation collision",
        )
        local = r["origin"] == "LOCAL"
        require(
            r["origin"] in ("LOCAL", "HISTORICAL")
            and r["attempts"] == str(int(local))
            and re.fullmatch(r"0|[1-9][0-9]*", r["tokens"])
            and re.fullmatch(r"(?:0|[1-9][0-9]*)(?:\.[0-9]+)?", r["seconds"]),
            "charge schema",
        )
        if local:
            require(
                r["request"] not in charged and int(r["tokens"]) > 0,
                "duplicate local cost",
            )
            charged.add(r["request"])
        else:
            require(r["tokens"] == r["seconds"] == "0", "cached charge")
    require(
        len(groups) == 9 and len(requests) == 18 and len(charged) == 9,
        "historical request census",
    )
    for group in groups.values():
        require(
            sum(r["parent"] == BASE for r in group) == 1
            and len({r["body"] for r in group}) == len(group),
            "missing original or duplicate body",
        )
        original = next(r for r in group if r["parent"] == BASE)
        require(
            all(
                (r["origin"] == "HISTORICAL") == (r["request"] == original["request"])
                for r in group
            ),
            "misallocated request cost",
        )
        selected = [
            a
            for r in group
            if r["selected_by"] != "NONE"
            for a in r["selected_by"].split("|")
        ]
        require(sorted(selected) == list("ABCD"), "winner duplication")
    require(
        Counter(r["parent"] for r in rows) == {BASE: 9, LEAD: 11, SUMMARY: 1},
        "historical parent counts",
    )


def contrast(left, right, metric):
    """Mean of all same-parent slots. Shared missing variables cancel only by identity."""
    require(
        left and right and len({x["family"] for x in left + right}) == 1, "not paired"
    )
    known = Fraction()
    weights = defaultdict(Fraction)
    missing = False
    side = []
    for sign, group in [(1, left), (-1, right)]:
        hits = 0
        unknown = 0
        for r in group:
            value = r[metric]
            require(value in ("0", "1", NA), "nonbinary metric")
            coeff = Fraction(sign, len(group))
            if value == NA:
                missing = True
                unknown += 1
                obs = r["observation"]
                identity = (
                    r["request"],
                    obs,
                    r["ordinal"] if obs == NA else None,
                    r["source_map"] if metric in ("source_target", "strict") else None,
                )
                weights[identity] += coeff
            else:
                hits += int(value)
                known += coeff * int(value)
        side.append(
            (
                str(Fraction(hits, len(group))) if not unknown else NA,
                str(Fraction(hits, len(group))),
                str(Fraction(hits + unknown, len(group))),
            )
        )
    return {
        "left_mean": side[0][0],
        "right_mean": side[1][0],
        "left_low": side[0][1],
        "left_high": side[0][2],
        "right_low": side[1][1],
        "right_high": side[1][2],
        "delta": NA if missing else str(known),
        "low": str(known + sum(min(w, 0) for w in weights.values())),
        "high": str(known + sum(max(w, 0) for w in weights.values())),
    }


def summarize(rows):
    n = len(rows)
    require(n and len({r["family"] for r in rows}) == n, "duplicate family weight")
    values = [Fraction(r["delta"]) for r in rows if r["delta"] != NA]

    def avg(field):
        return str(sum(Fraction(r[field]) for r in rows) / n)

    return {
        "families": n,
        "observed": len(values),
        "missing": n - len(values),
        "wins": sum(x > 0 for x in values),
        "losses": sum(x < 0 for x in values),
        "ties": values.count(0),
        "mean_delta": str(sum(values) / len(values)) if values else NA,
        "mean_bounds": [avg("low"), avg("high")],
        "left_mean_bounds": [avg("left_low"), avg("left_high")],
        "right_mean_bounds": [avg("right_low"), avg("right_high")],
    }


def costs(group):
    return {
        "families": len({r["family"] for r in group}),
        "slots": len(group),
        "distinct_requests": len({r["request"] for r in group}),
        "historical_slots": sum(r["origin"] == "HISTORICAL" for r in group),
        "local_attempts_006": sum(int(r["attempts"]) for r in group),
        "tokens_006": sum(int(r["tokens"]) for r in group),
        "seconds_006": str(sum(Decimal(r["seconds"]) for r in group)),
    }


def recount(rows):
    groups = defaultdict(lambda: defaultdict(list))
    for x in rows:
        groups[x["family"]][x["parent"]].append(x)
    result = []
    contrasts = {}
    for left, right in PAIRINGS:
        label = f"{left}_minus_{right}"
        units = {
            k: (g[left], g[right])
            for k, g in groups.items()
            if left in g and right in g
        }
        if SUMMARY in (left, right):
            require(set(units) == {"R019"}, "unpaired parent")
        contrasts[label] = {}
        for metric in METRICS:
            section = []
            for family, (a, b) in sorted(units.items()):
                section.append(
                    {
                        "family": family,
                        "left": left,
                        "right": right,
                        "metric": metric,
                        "left_ordinals": "|".join(r["ordinal"] for r in a),
                        "right_ordinals": "|".join(r["ordinal"] for r in b),
                        **contrast(a, b, metric),
                    }
                )
            result.extend(section)
            contrasts[label][metric] = summarize(section)
    edits = [r for r in rows if r["parent"] != BASE]
    selected = [r for r in edits if r["selected_by"] != "NONE"]
    require(
        len(selected) == 1
        and (selected[0]["family"], selected[0]["ordinal"], selected[0]["selected_by"])
        == ("R125", "2", "A|C"),
        "winner scope",
    )
    summary = {
        "scope": "006_ALL_ELIGIBLE_HISTORICAL_DIAGNOSTIC",
        "unit": "equal families after mean of all same-parent slots",
        "costs_by_parent": {
            p: costs([x for x in rows if x["parent"] == p])
            for p in (BASE, LEAD, SUMMARY)
        },
        "costs_all": costs(rows),
        "selected_previews": costs(selected),
        "unselected_previews": costs([r for r in edits if r not in selected]),
        "contrasts": contrasts,
        "new_007_attempts": 0,
        "causal_claim": NA,
    }
    return result, summary


def cross_check(rows, summary):
    prior = json.loads((OLD / "paired_summary.json").read_text(encoding="utf-8-sig"))
    diagnostic = json.loads(
        (OUT / "history_summary.json").read_text(encoding="utf-8-sig")
    )["diagnostic"]
    total = summary["costs_all"]
    require(
        total["tokens_006"] == prior["tokens"] == diagnostic["local_tokens_006"]
        and Decimal(total["seconds_006"])
        == Decimal(str(prior["seconds"]))
        == Decimal(str(diagnostic["local_seconds_006"]))
        and total["local_attempts_006"]
        == prior["new_attempts"]
        == diagnostic["local_attempts_006"],
        "resource totals",
    )
    trace = keyed([x for x in read(OUT / "transfer_pairs.csv") if x["question"] == "3"])
    deltas = keyed(read(OLD / "paired_deltas.csv"))
    originals = {x["family"]: x for x in rows if x["parent"] == BASE}
    previews = {(x["family"], x["ordinal"]): x for x in rows if x["parent"] != BASE}
    require(previews.keys() == trace.keys() == deltas.keys(), "pair scope")
    for key, r in previews.items():
        base = originals[r["family"]]
        t = trace[key]
        require(
            t["original"] == base["ordinal"]
            and t["request_same"] == str(int(r["request"] == base["request"]))
            and t["answer_same"] == str(int(r["answer"] == base["answer"])),
            "transmission",
        )
        for m in METRICS:
            value = contrast([r], [base], m)["delta"]
            require(deltas[key][m] == value, "prior delta")
            column = {
                "answer_match": "match_delta",
                "citation_located": "located_delta",
                "strict": "strict_delta",
            }.get(m)
            if column:
                require(t[column] == value, "trace delta")


def table(rows):
    buffer = io.StringIO()
    w = csv.DictWriter(buffer, fieldnames=list(rows[0]), lineterminator="\n")
    w.writeheader()
    w.writerows(rows)
    return buffer.getvalue()


def run(export=False):
    slots = slot_join()
    pairs, summary = recount(slots)
    cross_check(slots, summary)
    projections = {
        "parent_slots.csv": table(slots),
        "parent_pairs.csv": table(pairs),
        "parent_summary.json": json.dumps(summary, indent=2) + "\n",
    }
    for name, text in projections.items():
        path = OUT / name
        require(path.resolve() == path, "linked result")
        if export and not path.exists():
            with path.open("x", encoding="utf8", newline="") as f:
                f.write(text)
        require(path.read_text(encoding="utf8") == text, "projection drift: " + name)
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument(
        "--export", action="store_true", help="create missing public tables only"
    )
    print(json.dumps(run(p.parse_args().export)["costs_all"]))
