"""Read-only 007 review. Run directly with python -I -S, without a virtualenv."""

import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "research/results/core-research007"
if __name__ == "__main__":
    sys.path[:0] = [str(ROOT), str(ROOT / "src")]


def insist(check, name):
    if not check:
        raise ValueError(name)


def same(a, b):
    def norm(x):
        return json.dumps(x, sort_keys=True, allow_nan=False)

    return norm(a) == norm(b)


def obj(name):
    def unique(pairs):
        insist(len(pairs) == len(dict(pairs)), "duplicate key")
        return dict(pairs)

    return json.loads(
        (OUT / name).read_text(encoding="utf-8"), object_pairs_hook=unique
    )


def table(name):
    with (OUT / name).open(encoding="utf-8", newline="") as src:
        reader = csv.DictReader(src, strict=True)
        insist(
            len(reader.fieldnames) == len(set(reader.fieldnames)), "duplicate column"
        )
        rows = list(reader)
        insist(
            all(None not in r and None not in r.values() for r in rows), "missing field"
        )
        return rows


def verify_reconstruction(prefix, tables):
    """Compare with committed files. Never replace evidence on replay."""
    expected = {p.name.removeprefix(prefix + "_") for p in OUT.glob(prefix + "_*.csv")}
    expected.update(
        p.name.removeprefix(prefix + "_") for p in OUT.glob(prefix + "_*.json")
    )
    insist(set(tables) == expected and expected, "partial reconstruction")
    for name, rebuilt in tables.items():
        path = prefix + "_" + name
        actual = obj(path) if name.endswith(".json") else table(path)
        insist(same(actual, rebuilt), "reconstruction drift: " + path)


def check_empty(stage, deltas, slots, summary):
    expect = table("families.csv")
    insist(
        len(stage) == len(expect) == 160 and not slots and not deltas, "sample mismatch"
    )
    for r, f in zip(stage, expect, strict=True):
        insist(
            all(v == f[k] if k in f else v == "UNKNOWN" for k, v in r.items())
            and r["opportunity"] == r["sampled"] == r["qualified"] == "0",
            "incorrectly attributed fallback",
        )
    insist(
        summary["result"] == "NO_ELIGIBLE_PAIR"
        and summary["identity_fallbacks"] == 160
        and summary["fallback_net_count"] == [0, 0]
        and summary["max_attempts"] == 60
        and all(
            type(summary[n]) is int and summary[n] == 0
            for n in (
                "new_attempts",
                "tokens",
                "paid_calls",
                "slots",
                "sampled",
                "opportunities",
                "unique_requests",
                "fallback_observations",
                "different_parent_inputs",
                "all_three_different",
            )
        ),
        "empty-batch spending",
    )
    expected = {"lead_minus_original", "index_minus_original", "lead_minus_index"}
    insist(
        set(summary["contrasts"]) == {"all_potential", "opportunity", "sampled"},
        "cohorts",
    )
    for group, contrasts in summary["contrasts"].items():
        n = 160 if group == "all_potential" else 0
        insist(set(contrasts) == expected, "contrast set")
        for by_metric in contrasts.values():
            insist(
                set(by_metric)
                == {"answer_match", "strict", "citation_located", "source_target"},
                "metric set",
            )
            for r in by_metric.values():
                insist(
                    r["mean_delta"] == "UNKNOWN"
                    and r["wins"] == r["losses"] == r["ties"] == r["observed"] == 0
                    and r["families"] == r["missing"] == n
                    and r["net_count_bounds"] == ([-160, 160] if n else "UNKNOWN")
                    and r["mean_bounds"] == (["-1", "1"] if n else "UNKNOWN"),
                    "unknown counted as measured",
                )


def check_losses():
    f = table("loss_funnel.csv")
    offers = table("offers.csv")
    old = [r for r in offers if r["old_eligible"] == "1"]
    new = [r for r in offers if r["route"] == "RESEARCH"]
    d = table("loss_offers.csv")
    summary = obj("loss_summary.json")
    by = {(r["family"], r["ordinal"]): r for r in d}
    insist(len(d) == len(by) == len(old) + len(new) == 57, "loss keys")
    for r in old + new:
        row = by[r["family"], r["ordinal"]]
        flags = set(r["reason"].split("|"))
        insist(
            flags == set(row["gates"].split("|"))
            and len(flags) == int(row["gate_count"])
            and all(r[k] == row[k] for k in ("route", "parent", "body", "method"))
            and int(row["charge"]) == int(r["cost"]),
            "loss identity",
        )
    insist(
        [r["family"] for r in f] == [r["family"] for r in table("families.csv")],
        "loss families",
    )
    for col in ("lead", "index"):
        insist(Counter(r[col + "_loss"] for r in f) == summary[col], "unexplained loss")
    total = Counter(r["family"] for r in new)
    insist(
        sum(not total[r["family"]] for r in f) == summary["no_generation"] == 142,
        "missing candidates",
    )
    for r in f:
        insist(
            total[r["family"]] == int(r["lead"]) + int(r["index"]), "candidate count"
        )
    insist(
        Counter(s for r in new for s in r["reason"].split("|"))
        == summary["new"]["overlap"]["gates"],
        "gate overlap",
    )
    cross = {
        (u["family"], u["ordinal"], v["ordinal"])
        for u in new
        for v in new
        if u["family"] == v["family"]
        and u["parent"] < v["parent"]
        and u["body"] != v["body"]
    }
    pairs = table("loss_cross.csv")
    insist(
        len(cross) == len(pairs) == 6
        and cross == {(x["family"], x["lead"], x["index"]) for x in pairs}
        and len({(k, by[k, a]["body"], by[k, b]["body"]) for k, a, b in cross})
        == summary["cross_distinct_bodies"]
        == 4,
        "cross-parent counts",
    )


def check_review():
    from geo.experiments.geo007_blind import FIELDS, agreement
    from scripts.geo007_blind import practice, public_slots

    status = obj("blind_status.json")
    insist(
        status["mode"] == "RESTRICTED"
        and status["identity_verified"] is False
        and status["primary_ballots"] == status["arbitration_ballots"] == 0
        and status["human_status"] == status["causal_adoption"] == "UNKNOWN",
        "unverified human label",
    )
    slots = public_slots()
    groups = {"historical_mismatch": True, "paired_retest": False}
    insist(set(status["groups"]) == set(groups), "source groups")
    for group, flag in groups.items():
        ids = [v for (_, i), v in slots.items() if (i == -1) == flag]
        r = status["groups"][group]
        insist(
            len(ids) == r["slots"]
            and len(set(ids)) == r["materials"]
            and r["claims"] == (12 if flag else 19)
            and set(r["fields"]) == set(FIELDS),
            "blind subjects",
        )
        for v in r["fields"].values():
            insist(
                same(v, agreement([], ["UNKNOWN"] * r["claims"])), "invented judgment"
            )
    insist(same(practice(), obj("blind_practice.json")), "practice drift")


def check():
    from scripts import geo007_acceptance as tests
    from scripts import geo007_causal as causal
    from scripts import geo007_controls as controls
    from scripts import geo007_exposure as exposure
    from scripts import geo007_pairs as pairs
    from scripts import geo007_parent_check as parent
    from scripts import geo007_transfer_check as trace

    trace.check()
    parent.run()
    controls.check()
    verify_reconstruction("exposure", exposure.build())
    stats = pairs.check()
    check_empty(
        table("paired_families.csv"),
        table("paired_deltas.csv"),
        table("paired_slots.csv"),
        stats,
    )
    check_losses()
    check_review()
    grid = causal.validate_grid(causal.design(), causal.toy_evidence())
    causal.verify_projection(
        OUT / "causal_cells.csv",
        OUT / "causal_validation.json",
        grid,
        causal.summarize(grid),
    )
    data = tests.check()
    diagnostic = obj("history_summary.json")["diagnostic"]
    return {
        "historical_distinct_parent_inputs": len(
            diagnostic["cross_parent_distinct_inputs"]
        ),
        "new_distinct_parent_inputs": stats["different_parent_inputs"],
        "new_slots": stats["slots"],
        "new_attempts": stats["new_attempts"],
        "real_review": "UNKNOWN",
        "causal": "NOT_RUN",
        "tests": data["distinct"],
        "raw_input_check": "AUTHORIZED_LOCAL_ONLY",
    }


if __name__ == "__main__":
    print(json.dumps(check(), ensure_ascii=False))
