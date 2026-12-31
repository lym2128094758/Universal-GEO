"""Read only the anonymous R1 ledger. Run with -I -S for the paired analysis."""

import argparse
import csv
import functools
import json
import operator
import random
from collections import Counter
from pathlib import Path
from statistics import fmean

OUT = Path(__file__).resolve().parents[1] / "research/results/core-research009"
NA = "UNKNOWN"
SEED = 9091207


def need(ok, why):
    if not ok:
        raise ValueError(why)


def rows(name):
    with (OUT / name).open(encoding="utf8", newline="") as f:
        data = csv.DictReader(f, strict=True)
        need(len(data.fieldnames) == len(set(data.fieldnames)), "duplicate header")
        result = list(data)
        need(
            all(None not in r and None not in r.values() for r in result),
            "ragged records",
        )
        return result


def index(data, fields):
    d = {tuple(r[z] for z in fields): r for r in data}
    need(len(d) == len(data), "duplicate identity")
    return d


def project(name, data, write):
    path = OUT / name
    if name.endswith(".json"):
        if write:
            path.write_text(
                json.dumps(data, indent=2, allow_nan=False) + "\n",
                encoding="utf8",
                newline="\n",
            )
        need(
            json.dumps(json.loads(path.read_text(encoding="utf8")), sort_keys=True)
            == json.dumps(data, sort_keys=True),
            "summary drift " + name,
        )
    else:
        if write:
            with path.open("w", encoding="utf8", newline="") as f:
                w = csv.DictWriter(f, list(data[0]), lineterminator="\n")
                w.writeheader()
                w.writerows(data)
        need(
            rows(name) == [{k: str(v) for k, v in r.items()} for r in data],
            "ledger drift " + name,
        )


def load():
    order = json.loads((OUT / "lock.json").read_text(encoding="utf8"))["order"]
    ids = [f"R{i:03}" for i in range(1, 161)]
    rng = random.Random(SEED)
    rng.shuffle(ids)
    slots = functools.reduce(
        operator.iadd, [rng.sample(range(1, 6), 5) for _ in range(32)], []
    )
    need(
        [z["family"] for z in order] == ids and [z["position"] for z in order] == slots,
        "order drift",
    )
    offers = rows("offers.csv")
    d = index(offers, ["family", "op"])
    need(set(d) == {(k, o) for k in ids for o in "HEF"}, "offer scope")
    expected = set()
    for i, k in enumerate(ids):
        for o in "HEF":
            r = d[k, o]
            need(
                int(r["order"]) == i + 1
                and r["phase"]
                == ("pilot" if i < 12 else "main" if i < 120 else "screen"),
                "phase drift",
            )
            need(
                r["first"] == r["all"].split("|")[0]
                and r["eligible"] == str(int(r["all"] == "PASS")),
                "gate mismatch",
            )
            if r["eligible"] == "1":
                need(
                    r["reversible"] == r["generated"] == "1" and int(r["cost"]) > 0,
                    "invalid edit",
                )
                if i < 120:
                    expected.update(
                        (k, q, a, j) for q in "12" for a in "AB" for j in ("O", o)
                    )
    key = ["family", "q", "arm", "op"]
    data = index(rows("ledger.csv"), key)
    marks = index(rows("marker_audit.csv"), key)
    need(set(data) == set(marks) == expected, "paired coverage")
    requests = {}
    for key, r in data.items():
        k, q, a, o = key
        aux = marks[key]
        need(
            r["request"] == aux["request"]
            and r["status"] == "complete"
            and r["reference_bound"] == "1",
            "feedback incomplete: stop instead of imputing",
        )
        need(
            all(
                r[v] == NA
                for v in ("correct", "complete", "semantic_support", "causal")
            ),
            "invented labels",
        )
        r.update(aux)
        base = data[k, q, a, "O"]
        need(
            r["prompt_changed"] == str(int(r["request"] != base["request"])),
            "input mismatch",
        )
        need(r["attempt"] == str(int(r["request"] not in requests)), "duplicate budget")
        need(
            requests.setdefault(r["request"], r["answer"]) == r["answer"],
            "response mismatch",
        )
        need(
            r["strict"]
            == str(
                int(
                    all(
                        r[n] == "1"
                        for n in ("match", "target_cited", "located", "ref_link")
                    )
                )
            ),
            "strict evidence",
        )
        need(
            r["id_strict"]
            == str(
                int(
                    all(
                        r[n] == "1"
                        for n in ("match", "id_target", "id_located", "ref_link")
                    )
                )
            ),
            "ID evidence",
        )
        need(
            r["id_target"] == str(int(r["explicit_id"] in r["target"].split("|"))),
            "source binding",
        )
        if a == "A":
            need(
                int(r["target"]) == slots[ids.index(k)]
                and int(r["sources"]) == 5
                and int(r["used"]) <= 1280,
                "A position",
            )
        else:
            need(int(r["used"]) <= 256 and int(r["sources"]) <= 5, "B packing")
    need(len(requests) <= 1920, "budget")
    return ids, d, data


def sign(x):
    return "+" if x > 0 else "-" if x < 0 else "="


def effects(values):
    if not values:
        return {"n": 0, "pp": NA, "ci": NA}
    rng = random.Random(SEED)
    samples = sorted(
        100 * fmean(rng.choices(values, k=len(values))) for _ in range(2000)
    )
    return {
        "n": len(values),
        "positive": sum(x > 0 for x in values),
        "negative": sum(x < 0 for x in values),
        "zero": values.count(0),
        "zero_rate": values.count(0) / len(values),
        "pp": 100 * fmean(values),
        "ci": [samples[49], samples[1949]],
    }


def paired(ids, offers, data):
    pairs = []
    summary = {}
    cols = (
        "strict",
        "id_strict",
        "match",
        "share",
        "chars",
        "word",
        "position",
        "id_share",
        "id_chars",
        "id_word",
        "id_position",
        "anchor",
        "lexical",
        "offset",
        "target_in",
        "split",
    )
    for a in "AB":
        for o in "HE":
            cases = [k for k in ids[:120] if offers[k, o]["eligible"] == "1"]
            changes = []
            means = {}
            for k in cases:
                for q in "12":
                    b = data[k, q, a, "O"]
                    r = data[k, q, a, o]
                    diff = {
                        z: float(r[z]) - float(b[z]) if NA not in (r[z], b[z]) else NA
                        for z in cols
                    }
                    changes.append(
                        {
                            "arm": a,
                            "op": o,
                            "family": k,
                            "q": q,
                            "base": b["request"],
                            "edit": r["request"],
                            "different_answer": int(r["answer"] != b["answer"]),
                            "visible": r["edit_seen"],
                            **diff,
                        }
                    )
            pairs.extend(changes)
            for z in cols:

                def values(op, a=a, z=z, cases=cases):
                    return [
                        float(data[k, q, a, op][z])
                        for k in cases
                        for q in "12"
                        if data[k, q, a, op][z] != NA
                    ]

                x, y = values("O"), values(o)
                means[z] = (
                    [fmean(x), fmean(y)]
                    if len(x) == len(y) == 2 * len(cases) and x
                    else NA
                )
            record = {
                "families": cases,
                "input_different": sum(r["base"] != r["edit"] for r in changes),
                "answer_different": sum(r["different_answer"] for r in changes),
                "means_original_edit": means,
            }
            for label in ("strict", "id_strict"):
                group = [[r[label] for r in changes if r["family"] == k] for k in cases]
                need(
                    all(len(g) == 2 and NA not in g for g in group),
                    "missing paired outcome",
                )
                deltas = list(map(fmean, group))
                both = Counter("".join(map(sign, g)) for g in group)
                cross = Counter(
                    (sign(r["anchor"]) if r["anchor"] != NA else "?") + sign(r[label])
                    for r in changes
                )
                record[label] = {
                    "edited": effects(deltas),
                    "fallback_120": effects(deltas + [0] * (120 - len(cases))),
                    "identities": 120 - len(cases),
                    "grid": {x + y: both[x + y] for x in "+=-" for y in "+=-"},
                    "anchor_cross": dict(cross),
                    "q1_up_q2_down": both["+-"],
                    "any_harm": fmean(min(g) < 0 for g in group) if group else NA,
                    "minimum": {k: min(g) for k, g in zip(cases, group, strict=True)},
                }
            summary[a + "_" + o] = record
    return pairs, summary


def review(write=False):
    ids, offers, data = load()
    pairs, summary = paired(ids, offers, data)
    project("pairs.csv", pairs, write)
    report = {
        "by_arm": summary,
        "formats": dict(Counter(r["format"] for r in data.values())),
        "attempts": sum(int(r["attempt"]) for r in data.values()),
        "tokens": sum(int(r["tokens"]) for r in data.values()),
        "seconds": round(sum(float(r["seconds"]) for r in data.values()), 4),
        "offers": {},
    }
    for op in "HEF":
        group = [r for (k, o), r in offers.items() if o == op]
        report["offers"][op] = {
            "generated": sum(int(r["generated"]) for r in group),
            "eligible": sum(int(r["eligible"]) for r in group),
            "first": dict(Counter(r["first"] for r in group)),
            "all": dict(Counter(z for r in group for z in r["all"].split("|"))),
        }
    project("effects.json", report, write)
    print({k: v for k, v in report.items() if k not in ("offers", "by_arm")})
    for op, v in report["offers"].items():
        print(op, v["generated"], v["eligible"], v["first"])
    for group, r in summary.items():
        print(
            group,
            r["strict"]["edited"],
            r["id_strict"]["edited"],
            r["answer_different"],
        )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--export", action="store_true")
    review(p.parse_args().export)
