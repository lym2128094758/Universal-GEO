"""Read-only cross-check of the anonymous supplementary evidence. Standard library."""

import csv
import json
import sys
from collections import Counter
from pathlib import Path

from scripts.review001_verify import IDS, checked, require, verify


def records(root, name):
    with (root / (name + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def index(rows, expected):
    out = {r["id"]: r for r in rows}
    require(len(out) == len(rows) and set(out) == set(expected), "case coverage")
    return out


def classify(row):
    for key, value, label in (
        ("observed", "0", "缺测"),
        ("strict", "1", "严格命中"),
        ("wrong_source", "1", "竞争来源"),
        ("abstained", "1", "未回答"),
        ("correct", "0", "答案不符"),
    ):
        if row[key] == value:
            return label
    return "引文未对齐"


def check_history(rows, expected):
    index(rows, (f"R{i:05}" for i in range(1, 3353)))
    require(
        set(expected) == {r["label"] for r in rows} == {"safe", "danger", "uncertain"},
        "safety classes",
    )
    for row in rows:
        prior, after = row["before"], row["after"]
        require(prior in ("AUTO_PASS", "HARD_BLOCK", "REVIEW_REQUIRED"), "prior state")
        require(after in (prior, "HARD_BLOCK"), "relaxed safety")
        require(row["additional"] == str(int(after != prior)), "additional blocks")
        require(not row["alert"] or after == "HARD_BLOCK", "unsafe release")
        require(row["label"] != "danger" or after != "AUTO_PASS", "dangerous pass")
    for label, group in expected.items():
        subset = [r for r in rows if r["label"] == label]
        require(
            group
            == {
                "n": len(subset),
                "additional": sum(int(r["additional"]) for r in subset),
                "before": dict(Counter(r["before"] for r in subset)),
                "after": dict(Counter(r["after"] for r in subset)),
            },
            "safety totals",
        )


def crosscheck(root):
    def get(name):
        return json.loads((root / (name + ".json")).read_bytes())

    primary = verify(root)
    by = checked(records(root, "ledger"))
    desk = index(records(root, "desk"), IDS)
    live = index(records(root, "workbench"), IDS)
    changed = {k for k in IDS if by[k, "PICK", "preview"]["changed"] == "1"}
    retrieval = index(records(root, "retrieval"), changed)
    stats = get("desk")
    total = Counter()
    for k in IDS:
        a, b = by[k, "ORIGINAL", "preview"], by[k, "PICK", "preview"]
        w = live[k]
        item = desk[k]
        require(
            w["pick"] == b["method"]
            and w["different"] == "0"
            and w["candidate"] == b["review"],
            "decision",
        )
        require(
            w["plan_open"] in ("0", "1")
            and w["plan_open"] == item["opened"]
            and w["candidate"] <= w["plan_open"],
            "plan",
        )
        n, blocked, review = (
            int(item[key]) for key in ("options", "blocked", "review")
        )
        require(
            min(n, blocked, review) >= 0 and n == blocked + review, "candidate counts"
        )
        require(item["opened"] == "1" or n == 0, "closed plan")
        require(
            (item["first"] in ("ORIGINAL", "UNSUPPORTED_MARKUP")) == (review == 0),
            "first choice",
        )
        require(
            item["first"] != "UNSUPPORTED_MARKUP" or item["opened"] == "0", "markup"
        )
        total.update(
            {
                "n": 1,
                "markup": int(item["first"] == "UNSUPPORTED_MARKUP"),
                "opened": int(w["plan_open"]),
                "available": int(review > 0),
                "multiple": int(review >= 2),
                "options": n,
                "blocked": blocked,
                "rechecked": n,
            }
        )
        if k not in changed:
            continue
        require(
            review > 0 and item["first"] == b["method"], "missing supervised option"
        )
        r = retrieval[k]
        require((r["old"], r["new"]) == (classify(a), classify(b)), "outcome reason")
        for key in ("before", "after", "context_changed"):
            require(r[key] in ("0", "1"), "retrieval flag")
        for val, flag in ((a, "before"), (b, "after")):
            require(val["strict"] != "1" or r[flag] == "1", "strict without evidence")
        result = (
            "缺测"
            if not (a["strict"] and b["strict"])
            else (
                "持平"
                if a["strict"] == b["strict"]
                else ("提升" if b["strict"] == "1" else "下降")
            )
        )
        require(r["change"] == result, "paired change")
    require(all(stats[k] == v for k, v in total.items()), "desktop totals")
    require(stats["publish"] == stats["human"] == 0, "unauthorized claim")
    states = stats["states"]
    require(
        all(
            s["state"] in ("HARD_BLOCK", "REVIEW_REQUIRED")
            and type(s["n"]) is int
            and s["n"] > 0
            for s in states
        ),
        "desktop states",
    )
    require(
        sum(s["n"] for s in states) == total["options"]
        and sum(s["n"] for s in states if s["state"] == "HARD_BLOCK")
        == total["blocked"],
        "state totals",
    )
    replay = get("replay")
    require(
        replay["plans_open"] == total["opened"]
        and replay["preview_after_plan"] == len(changed)
        and replay["decision_drift"] == [],
        "replay",
    )
    require(
        replay["verified"] == len(IDS)
        and replay["choices"] == len(IDS) * 6
        and replay["human"] == replay["paid"] == replay["production"] == 0,
        "scope",
    )
    for x, y in zip(replay["independent"], primary["primary"], strict=True):
        require(
            all(
                x[key] == y[key]
                for key in ("other", "delta", "ci", "wins", "losses", "p")
            ),
            "independent statistics",
        )
    check_history(records(root, "safety"), get("safety"))
    leads = records(root, "lead-replay")
    require(
        len({r["id"] for r in leads}) == len(leads) == 18
        and all(r["prior"] == r["current"] for r in leads),
        "lead replay",
    )
    require(
        any(
            r["id"] == "S00"
            and r["current"] == "HARD_BLOCK"
            and "ELIGIBILITY_DRIFT" in r["alert"]
            for r in leads
        ),
        "qualification",
    )
    return {
        "cells": primary["cells"],
        "desk": total,
        "changed": len(changed),
        "history": 3352,
        "lead": len(leads),
        "verified": True,
    }


if __name__ == "__main__":
    print(json.dumps(crosscheck(Path(sys.argv[1]))))
