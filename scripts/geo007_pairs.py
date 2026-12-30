"""Family contrasts for GEO007. Public anonymous data only, no inference import."""

import csv
import json
import math
import re
from collections import Counter, defaultdict
from fractions import Fraction
from io import StringIO
from pathlib import Path

OUT = Path(__file__).resolve().parents[1] / "research/results/core-research007"
NA = "UNKNOWN"
ARMS = ("original", "lead", "index")
CONTRASTS = (("lead", "original"), ("index", "original"), ("lead", "index"))
METRICS = ("answer_match", "citation_located", "source_target", "strict")
FIELDS = (
    "family",
    "slot",
    "ordinal",
    "request",
    "mapping",
    "used",
    "reply",
    "origin",
    "answer",
    "answer_match",
    "citation_located",
    "source_target",
    "quote_matches_answer",
    "strict",
    "attempts",
    "tokens",
    "seconds",
)
DIFFS = (
    "family",
    "left",
    "right",
    "request_changed",
    "same_answer",
    "map_changed",
    *METRICS,
)
VERSION = "GE02-Q25-007-v1"
IDS = [f"R{n:03}" for n in range(1, 161)]


def need(condition, message):
    if not condition:
        raise ValueError(message)


def text_table(data, fields):
    stream = StringIO()
    out = csv.DictWriter(stream, fieldnames=fields, lineterminator="\n")
    out.writeheader()
    out.writerows(data)
    return stream.getvalue()


def checked_table(path, fields=None):
    with path.open(encoding="utf-8", newline="") as src:
        table = csv.DictReader(src)
        header = table.fieldnames
        need(
            header
            and len(set(header)) == len(header)
            and (not fields or tuple(header) == fields),
            "table schema",
        )
        data = list(table)
    need(all(None not in x and None not in x.values() for x in data), "malformed table")
    return data


def validate_slots(families, slots):
    expected = [
        (r["family"], a, str(r[a]))
        for r in families
        if str(r["sampled"]) == "1"
        for a in ARMS
    ]
    need(
        [r["family"] for r in families] == IDS
        and len(expected) <= 60
        and all(
            str(r["sampled"]) in ("0", "1")
            and str(r["opportunity"]) in ("0", "1")
            and int(r["sampled"]) <= int(r["opportunity"])
            and (
                not int(r["opportunity"])
                or (
                    len({str(r[a]) for a in ARMS}) == 3
                    and all(str(r[a]).isdecimal() for a in ARMS)
                )
            )
            for r in families
        ),
        "sample scope",
    )
    need(
        [(r["family"], r["slot"], r["ordinal"]) for r in slots] == expected,
        "wrong or repeated slots",
    )
    requests = {}
    sources = {}
    possible = {}
    labels = defaultdict(dict)
    for r in slots:
        need(set(r) == set(FIELDS), "unexpected slot column")
        key = r["request"]
        need(
            re.fullmatch(r"Q(?:0|[1-9]\d*)", key) and 1 <= int(r["used"]) <= 256,
            "context",
        )
        mapping = r["mapping"].split("|")
        parts = [item.partition("=")[2] for item in mapping]
        need(
            len(set(parts)) == len(parts)
            and all(
                re.fullmatch(rf"S{i}=(?:T(?:0|[1-9]\d*)|C[01])", x)
                for i, x in enumerate(mapping, 1)
            ),
            "unbound source",
        )
        need(
            r["reply"]
            in (
                "complete",
                "invalid",
                "incomplete",
                "unavailable",
                "QUARANTINED",
                "RESERVED",
                "NOT_RUN",
            ),
            "reply",
        )
        need(
            r["origin"]
            in ("LOCAL", "HISTORICAL", "REUSED", "RESERVED", "QUARANTINED", "NOT_RUN"),
            "origin",
        )
        first = key not in requests
        need(
            first == (r["origin"] != "REUSED")
            and (not first or key == "Q" + str(len(requests))),
            "duplicate charge or absent receipt",
        )
        if first:
            need(
                all(
                    (r["reply"] == flag) == (r["origin"] == flag)
                    for flag in ("RESERVED", "NOT_RUN", "QUARANTINED")
                ),
                "receipt provenance",
            )
        need(
            r["attempts"] == str(int(r["origin"] in ("LOCAL", "RESERVED"))),
            "reservation",
        )
        for field in ("seconds", "tokens"):
            v = r[field]
            if r["origin"] == "RESERVED":
                need(v == NA, "unknown resource cost")
            elif r["origin"] != "LOCAL":
                need(v == "0", "shared charge")
            elif v != NA:
                need(
                    math.isfinite(float(v))
                    and float(v) >= 0
                    and (field != "tokens" or v.isdecimal()),
                    "invalid charge",
                )
        if r["reply"] == "complete":
            need(
                all(
                    r[z] in ("0", "1")
                    for z in (
                        "answer_match",
                        "citation_located",
                        "quote_matches_answer",
                        "strict",
                    )
                )
                and r["source_target"] in ("0", "1", NA),
                "endpoint",
            )
            need(
                r["citation_located"] == "0" or r["source_target"] != NA,
                "unresolved source",
            )
            need(
                r["source_target"] == NA
                or any(
                    x.startswith("T" if r["source_target"] == "1" else "C")
                    for x in parts
                ),
                "role location",
            )
            need(
                r["strict"]
                == str(
                    int(
                        all(
                            r[z] == "1"
                            for z in (
                                "answer_match",
                                "citation_located",
                                "source_target",
                                "quote_matches_answer",
                            )
                        )
                    )
                ),
                "false strict",
            )
            need(
                r["quote_matches_answer"] == "0" or r["answer_match"] == "1",
                "unmatched reference",
            )
            group = labels[r["family"]]
            if r["answer"] not in group:
                need(r["answer"] == "A" + str(len(group)), "answer class")
                group[r["answer"]] = r["answer_match"]
            need(group[r["answer"]] == r["answer_match"], "answer class drift")
        else:
            need(
                all(r[z] == NA for z in (*METRICS, "answer", "quote_matches_answer")),
                "invented observation",
            )
        # The model emitted a single source label. Across all rebindings,
        # at least one common index must explain its target/competitor role.
        if r["source_target"] != NA:
            positions = {
                i
                for i, p in enumerate(parts)
                if p.startswith("T") == bool(int(r["source_target"]))
            }
            common = possible.setdefault(key, positions)
            common.intersection_update(positions)
            need(common, "incompatible mapped source")
        shared = (
            len(parts),
            r["source_target"] == NA,
            *(r[z] for z in ("used", "reply", "citation_located")),
        )
        need(
            requests.setdefault(key, shared) == shared,
            "same request different answer metadata",
        )
        shared = (r["answer"], r["answer_match"], r["quote_matches_answer"])
        need(
            sources.setdefault((r["family"], key), shared) == shared,
            "same question contradictory answer",
        )
        need(
            sources.setdefault(
                (r["family"], key, r["mapping"]), (r["source_target"], r["strict"])
            )
            == (r["source_target"], r["strict"]),
            "attribution drift",
        )


def difference(a, b, m):
    """Observed contrast and its binary count bounds, retaining known sides."""
    x, y = a[m], b[m]
    if x != NA and y != NA:
        value = int(x) - int(y)
        return value, value, value
    linked = a["request"] == b["request"] and (
        m in ("answer_match", "citation_located") or a["mapping"] == b["mapping"]
    )
    if linked:
        need(x == y == NA, "shared missingness")
        return NA, 0, 0
    return (
        NA,
        (0 if x == NA else int(x)) - (1 if y == NA else int(y)),
        (1 if x == NA else int(x)) - (0 if y == NA else int(y)),
    )


def bounds(values, n):
    need(len(values) <= n, "excess pairs")
    valid = [d for d, _, _ in values if d != NA]
    absent = n - len(values)
    low = sum(d for _, d, _ in values) - absent
    high = sum(d for _, _, d in values) + absent
    return {
        "families": n,
        "observed": len(valid),
        "missing": n - len(valid),
        "wins": valid.count(1),
        "losses": valid.count(-1),
        "ties": valid.count(0),
        "mean_delta": str(Fraction(sum(valid), len(valid))) if valid else NA,
        "net_count_bounds": [low, high] if n else NA,
        "mean_bounds": [str(Fraction(low, n)), str(Fraction(high, n))] if n else NA,
    }


def absolute(rows, metric, size):
    values = [int(r[metric]) for r in rows if r[metric] != NA]
    n = len(values)
    return {
        "observed": n,
        "ones": sum(values),
        "unknown": size - n,
        "count_bounds": [sum(values), sum(values) + size - n] if size else NA,
    }


def summarize(families, slots):
    slots = [{k: str(v) for k, v in r.items()} for r in slots]
    validate_slots(families, slots)
    groups = defaultdict(dict)
    for x in slots:
        groups[x["family"]][x["slot"]] = x
    deltas = []
    stage = []
    measures = defaultdict(list)
    opportunity = sum(int(r["opportunity"]) for r in families)
    for f in families:
        k = f["family"]
        group = groups.get(k)
        item = {
            name: f[name]
            for name in (
                "family",
                "generated",
                "generated_parents",
                "distinct_edits",
                "qualified",
                "parents",
                "distinct_qualified",
                "visible_changed",
                "visible_gain",
                "opportunity",
                "sampled",
                "status",
            )
        }
        if group:
            item["requests"] = len({r["request"] for r in group.values()})
            item["different_parent_inputs"] = int(
                group["lead"]["request"] != group["index"]["request"]
            )
            item["all_three_different"] = int(item["requests"] == 3)
            for u, v in CONTRASTS:
                a, b = group[u], group[v]
                row = {
                    "family": k,
                    "left": u,
                    "right": v,
                    "request_changed": int(a["request"] != b["request"]),
                    "same_answer": int(a["answer"] == b["answer"])
                    if NA not in (a["answer"], b["answer"])
                    else NA,
                    "map_changed": int(a["mapping"] != b["mapping"]),
                }
                for m in METRICS:
                    offset = difference(a, b, m)
                    measures[u, v, m].append(offset)
                    row[m] = offset[0]
                deltas.append(row)
                item[f"{u}_minus_{v}_strict"] = row["strict"]
        else:
            item.update(requests=NA, different_parent_inputs=NA, all_three_different=NA)
            for u, v in CONTRASTS:
                item[f"{u}_minus_{v}_strict"] = NA
        stage.append(item)

    def charge(name):
        if any(x[name] == NA for x in slots):
            return NA
        if name == "seconds":
            return round(sum(float(x[name]) for x in slots), 4)
        return sum(int(x[name]) for x in slots)

    stats = {
        "version": VERSION,
        "panel": len(families),
        "opportunities": opportunity,
        "sampled": len(groups),
        "slots": len(slots),
        "unique_requests": len({x["request"] for x in slots}),
        "origins": dict(Counter(r["origin"] for r in slots)),
        "different_parent_inputs": sum(
            x["different_parent_inputs"] == 1 for x in stage
        ),
        "all_three_different": sum(x["all_three_different"] == 1 for x in stage),
        "identity_fallbacks": len(families) - opportunity,
        "fallback_net_count": [0, 0],
        "fallback_observations": 0,
        "new_attempts": charge("attempts"),
        "max_attempts": 60,
        "tokens": charge("tokens"),
        "seconds": charge("seconds"),
        "paid_calls": 0,
        "body_changed_same_prompt": sum(
            x["right"] == "original" and not x["request_changed"] for x in deltas
        ),
        "changed_prompt_same_answer": sum(
            x["right"] == "original" and x["request_changed"] and x["same_answer"] == 1
            for x in deltas
        ),
        "match_without_strict": sum(
            x["answer_match"] == "1" and x["strict"] == "0" for x in slots
        ),
        "human_semantics": NA,
        "causal_use": NA,
        "independent_validation": False,
        "result": "NO_ELIGIBLE_PAIR" if not opportunity else "PAIRED_DIAGNOSTIC",
        "contrasts": {},
        "absolute": {},
    }
    for cohort, size in (
        ("sampled", len(groups)),
        ("opportunity", opportunity),
        ("all_potential", len(families)),
    ):
        stats["contrasts"][cohort] = {
            f"{u}_minus_{v}": {m: bounds(measures[u, v, m], size) for m in METRICS}
            for u, v in CONTRASTS
        }
        stats["absolute"][cohort] = {
            arm: {
                m: absolute([r for r in slots if r["slot"] == arm], m, size)
                for m in METRICS
            }
            for arm in ARMS
        }
    return stage, deltas, stats


def files(families, slots):
    stage, deltas, stats = summarize(families, slots)
    return {
        "paired_slots.csv": text_table(slots, FIELDS),
        "paired_deltas.csv": text_table(deltas, DIFFS),
        "paired_families.csv": text_table(stage, list(stage[0])),
        "paired_summary.json": json.dumps(stats, indent=2, ensure_ascii=False) + "\n",
    }


def check():
    from scripts.geo007_selection_check import check as selection_check

    audit = selection_check()
    families = checked_table(OUT / "families.csv")
    slots = checked_table(OUT / "paired_slots.csv", FIELDS)
    for name, text in files(families, slots).items():
        need(
            (OUT / name).read_text(encoding="utf8") == text,
            "paired output drift " + name,
        )
    stats = json.loads((OUT / "paired_summary.json").read_text(encoding="utf8"))
    need(
        stats["slots"] == audit["slots"] and stats["new_attempts"] <= 60,
        "paired cohort",
    )
    return stats


if __name__ == "__main__":
    info = check()
    print({k: v for k, v in info.items() if k not in ("absolute", "contrasts")})
