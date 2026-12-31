"""Standard library audit of frozen order, predictive metrics and retrieval deltas."""

import csv
import json
import math
import random
from collections import Counter, defaultdict
from pathlib import Path
from statistics import fmean

ROOT = Path(__file__).resolve().parents[1] / "research/results"
OUT = ROOT / "core-research011"
ARMS = "BSN"
PARENTS = {"P": "0011", "A": "0002", "D": "0005", "I": "0009", "T": "0007"}


def check(x, msg):
    if not x:
        raise ValueError(msg)


def read(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f, strict=True))


def equal(a, b):
    check(
        math.isfinite(float(a)) and abs(float(a) - float(b)) < 1e-9, "metric mismatch"
    )


def training(order):
    raw = read(ROOT / "core-research010b/scores.csv")
    features = read(OUT / "features.csv")
    fields = [
        "family",
        "q",
        "arm",
        "q_len",
        "q_unique",
        "q_digits",
        "sources",
        "used",
        "first_cover",
        "all_cover",
        "first_len",
    ]
    check(list(features[0]) == fields, "feature schema")
    check(
        Counter(r["status"] for r in raw) == {"complete": 712, "incomplete": 8}
        and len({r["request"] for r in raw}) == 720,
        "ledger",
    )
    grid = [(k, q, a) for k in list(order)[:120] for q in "12" for a in ARMS]

    def key(r):
        return r["family"], r["q"], r["arm"]

    y = {}
    c = {}
    for t, r, x in zip(grid, raw, features, strict=True):
        check(
            key(r) == key(x) == t
            and r["used"] == x["used"]
            and r["sources"] == x["sources"],
            "feature alignment",
        )
        check(
            0 <= float(x["first_cover"]) <= float(x["all_cover"]) <= 1
            and 0 < int(x["q_unique"]) <= int(x["q_len"])
            and 0 <= float(x["q_digits"]) <= 1
            and int(x["first_len"]) > 0,
            "feature range",
        )
        c[t] = float(x["all_cover"])
        if r["status"] == "complete" and r["strict"] in ("0", "1"):
            y[t] = int(r["strict"])
    cases = [
        k for k in list(order)[:120] if all((k, q, a) in y for q in "12" for a in ARMS)
    ]
    fold = {k: (order[k] - 1) % 5 for k in cases}
    check(len(cases) == 113, "complete pairs")
    pred = {}
    for t, r in zip(
        [z for z in grid if z[0] in cases], read(OUT / "oof.csv"), strict=True
    ):
        k, q, a = t
        check(
            key(r) == t and int(r["fold"]) == fold[k] and int(r["strict"]) == y[t],
            "OOF",
        )
        pred[t] = float(r["prob"])
        check(0 <= pred[t] <= 1, "probability")
        equal(r["gain"], pred[t] - pred[k, q, "B"])
        equal(r["actual"], y[t] - y[k, q, "B"])
    fixed = {}
    for i, r in zip(range(5), read(OUT / "folds.csv"), strict=True):
        tr = [t for t in pred if fold[t[0]] != i]
        fixed[i] = max(ARMS, key=lambda a, tr=tr: sum(y[z] for z in tr if z[2] == a))
        pos = sum(y[t] for t in tr)
        check(
            [int(r[n]) for n in ("fold", "train", "test", "positive", "negative")]
            == [i, len(tr) // 6, 113 - len(tr) // 6, pos, len(tr) - pos]
            and r["best"] == fixed[i]
            and r["fit"] == "L2",
            "training split",
        )
    policies = defaultdict(list)
    errors = defaultdict(list)
    for k, r in zip(cases, read(OUT / "decisions.csv"), strict=True):
        check(
            r["family"] == k
            and int(r["fold"]) == fold[k]
            and int(r["order"]) == order[k],
            "frozen order",
        )
        means = {}
        for name, data in (("p", pred), ("y", y), ("cov", c)):
            means[name] = {a: fmean(data[k, q, a] for q in "12") for a in ARMS}
            for a, v in means[name].items():
                equal(r[name + "_" + a], v)
        for a in "SN":
            diff = means["y"][a] - means["y"]["B"]
            errors[a, "family"].append(abs(means["p"][a] - means["p"]["B"] - diff))
            errors[a, "family_zero"].append(abs(diff))
            for q in "12":
                delta = y[k, q, a] - y[k, q, "B"]
                errors[a, "question"].append(
                    abs(pred[k, q, a] - pred[k, q, "B"] - delta)
                )
                errors[a, "question_zero"].append(abs(delta))
        for name, choice in {
            "B": "B",
            "S": "S",
            "N": "N",
            "uniform": ARMS,
            "train_best": fixed[fold[k]],
            "rule": max(ARMS, key=means["cov"].get),
            "learned": max(ARMS, key=means["p"].get),
        }.items():
            if name in ("train_best", "rule", "learned"):
                check(r[name] == choice, "decision")
            rate = fmean(means["y"][a] for a in choice)
            gain = rate - means["y"]["B"]
            if name == "learned":
                equal(gain, r["realized"])
            harm = fmean(any(y[k, q, a] < y[k, q, "B"] for q in "12") for a in choice)
            policies[name].append((choice, rate, gain, harm))
    stats = json.loads((OUT / "training.json").read_text())
    check(
        stats["families"] == len(cases) and set(stats["policies"]) == set(policies),
        "summary",
    )
    for (a, n), values in errors.items():
        equal(fmean(values), stats["mae"][a][n])
    for name, values in policies.items():
        rec = stats["policies"][name]
        choices, rates, gains, harms = zip(*values, strict=True)
        check(
            Counter(choices) == rec["choices"]
            and [rec[n] for n in ("up", "down", "flat")]
            == [sum(g > 0 for g in gains), sum(g < 0 for g in gains), gains.count(0)],
            "policy",
        )
        rng = random.Random(10107)
        samples = sorted(
            100 * sum(rng.choices(gains, k=113)) / 113 for _ in range(2000)
        )
        for a, b in zip(rec["ci_pp"], (samples[49], samples[1949]), strict=True):
            equal(a, b)
        equal(rec["pp"], 100 * fmean(gains))
        equal(rec["rate"], fmean(rates))
        equal(rec["any_harm"], fmean(harms))
    return stats["policies"]["learned"]["pp"]


def replay(order):
    ok = {}
    report = {}
    for v in ("v1", "v2", "v3", "v4", "v5"):
        rows = read(OUT / f"offers_{v}.csv")
        for (k, op), r in zip(
            [(k, o) for k in order for o in PARENTS], rows, strict=True
        ):
            check(
                (r["version"], r["family"], r["op"], r["parent"], int(r["order"]))
                == (v, k, op, PARENTS[op], order[k]),
                "offer",
            )
            check(
                r["all"].split("|")[0] == r["first"]
                and (r["eligible"] == "1") == (r["all"] == "PASS"),
                "veto",
            )
            if r["eligible"] == "1":
                check(
                    r["proved"] == r["generated"] == "1"
                    and int(r["end"]) > int(r["start"]) >= 0
                    and 0 < int(r["cost"]) <= 120,
                    "proof",
                )
                ok[v, k, op] = r
        report[v] = {
            "generated": sum(int(r["generated"]) for r in rows),
            "gate": sum(int(r["eligible"]) for r in rows),
            "families": len({r["family"] for r in rows if r["eligible"] == "1"}),
            "first": dict(Counter(r["first"] for r in rows)),
            "all": dict(Counter(z for r in rows for z in r["all"].split("|"))),
        }
    base = {}
    for (k, q), r in zip(
        [(k, q) for k in order for q in "12"], read(OUT / "baseline.csv"), strict=True
    ):
        check(
            (r["family"], r["q"]) == (k, q)
            and int(r["matched"]) == int(order[k] <= 120)
            and 0 < int(r["used"]) <= 256,
            "baseline",
        )
        base[k, q] = r
    rows = read(OUT / "matrix.csv")
    remaining = {(v, k, op, q, a) for v, k, op in ok for q in "12" for a in "AB"}
    ids = {}
    controls = {}
    for r in rows:
        v, k, op, q, a = [r[n] for n in ("version", "family", "op", "q", "arm")]
        check((v, k, op, q, a) in remaining, "unpaired")
        remaining.remove((v, k, op, q, a))
        offer = ok[v, k, op]
        check(
            all(r[n] == offer[n] for n in ("parent", "start", "end", "cost"))
            and r["citation_gain"] == r["semantic_support"] == "UNKNOWN",
            "labels",
        )
        identity = (r["body_id"], r["quality"], r["article_len"], r["sentence_len"])
        check(ids.setdefault((v, k, op), identity) == identity, "shared edit")
        bound = 256 if a == "B" else 1280
        for n in ("", "base_"):
            check(
                0 < int(r[n + "used"]) <= bound
                and 1 <= int(r[n + "sources"]) <= 5
                and 0 <= float(r[n + "cover"]) <= 1
                and r[n + "present"] in ("0", "1"),
                "budget",
            )
        ctrl = {n[5:]: u for n, u in r.items() if n.startswith("base_")}
        check(controls.setdefault((k, q, a), ctrl) == ctrl, "baseline drift")
        if a == "B":
            check(all(base[k, q][n] == u for n, u in ctrl.items()), "unmatched B")
        else:
            check(
                r["base_rank"] == r["rank"]
                and r["base_present"] == r["present"] == "1"
                and r["base_sources"] == r["sources"] == "5",
                "fixed A",
            )
        changed = r["base_input_id"] != r["input_id"]
        delta = r["base_target_id"] != r["target_id"]
        check(
            int(r["input_changed"]) == changed
            and int(r["target_changed"]) == delta
            and int(r["effective"]) == (changed and delta and r["present"] == "1"),
            "exposure",
        )
        check(
            r["direct"] in ("UNKNOWN", "0", "1")
            and (r["direct"] != "1" or r["effective"] == "1"),
            "direct",
        )
        equal(r["proxy_presence"], int(r["present"]) - int(r["base_present"]))
        equal(r["proxy_cover"], float(r["cover"]) - float(r["base_cover"]))
        check(
            int(r["end"]) - int(r["start"]) == int(r["sentence_len"])
            and int(r["end"]) <= int(r["article_len"]),
            "span",
        )
    check(not remaining, "missing replay")
    summary = {"versions": report, "checks": dict(Counter(t[1] for t in ids.values()))}
    for tier in ("gate", "retained"):
        for a in "BA":
            selected = {}
            for r in rows:
                if r["arm"] == a and (tier == "gate" or r["quality"] == "PASS"):
                    selected.setdefault((r["family"], r["body_id"], r["q"]), r)
            group = list(selected.values())
            families = {r["family"] for r in group}
            summary[tier + "_" + a] = {
                "bodies": len({r["body_id"] for r in group}),
                "families": len(families),
                "dual": sum(
                    len({r["parent"] for r in group if r["family"] == k}) >= 2
                    for k in families
                ),
                "direct_questions": sum(r["direct"] == "1" for r in group),
                "direct_bodies": len(
                    {r["body_id"] for r in group if r["direct"] == "1"}
                ),
                "direct_families": len(
                    {r["family"] for r in group if r["direct"] == "1"}
                ),
                "effective_families": len(
                    {r["family"] for r in group if r["effective"] == "1"}
                ),
                "effective_bodies": len(
                    {r["body_id"] for r in group if r["effective"] == "1"}
                ),
                "effective_questions": sum(int(r["effective"]) for r in group),
                "distinct_changed_inputs": len(
                    {r["input_id"] for r in group if r["effective"] == "1"}
                ),
                "sentence_lost": sum(
                    r["before_sentence"] > r["after_sentence"] for r in group
                ),
                "sentence_gained": sum(
                    r["before_sentence"] < r["after_sentence"] for r in group
                ),
                "coverage_sign": dict(
                    Counter(
                        "up"
                        if float(r["proxy_cover"]) > 0
                        else "down"
                        if float(r["proxy_cover"]) < 0
                        else "flat"
                        for r in group
                    )
                ),
            }
    return summary


def verify():
    seq = json.loads((ROOT / "core-research009/lock.json").read_text())["order"]
    order = {r["family"]: r["order"] for r in seq}
    check(list(order.values()) == list(range(1, 161)), "order")
    pp = training(order)
    result = replay(order)
    check(result == json.loads((OUT / "replay.json").read_text()), "replay summary")
    print(
        "verified 720 slots, 113 families, learned pp",
        round(pp, 6),
        "retained B",
        result["retained_B"],
    )


if __name__ == "__main__":
    verify()
