"""Recompute public BT005 checks without access to text, labels, models or a database."""

import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

from scripts.bt5_recount import differences, recount


def require(condition, message):
    if not condition:
        raise ValueError(message)


def table(h, name):
    with (h / (name + ".csv")).open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def manifest(ledger):
    normalized = Path(ledger).read_bytes().replace(b"\r\n", b"\n")
    return list(hashlib.sha256(normalized).digest())


def verify(h):
    def get(name):
        return json.loads((h / (name + ".json")).read_bytes())

    ledger = h / "trial-answers.csv"
    actual = recount(ledger)
    for name in ("stats-summary", "stats-recount"):
        expected = get(name)
        require(
            expected["canonical_digest_bytes"] == manifest(ledger),
            "normalized ledger changed",
        )
        expected["sha256"] = actual["sha256"]
        require(not differences(actual, expected), "paired results mismatch")
    answers = table(h, "trial-answers")
    arms = table(h, "stats-arms")
    for r in arms:
        a = [x for x in answers if x["view"] == r["view"] and x["arm"] == r["arm"]]
        require(len(a) == 120, "arm size")
        for key in (
            "observed",
            "strict",
            "correct",
            "cited",
            "retained",
            "changed",
            "safe",
            "review",
        ):
            require(
                sum(int(x[key] or 0) for x in a) == int(r[key]), "arm metric " + key
            )
        require(
            sum(int(x["strict"] or 0) * int(x["safe"]) for x in a)
            == int(r["strict_safe"]),
            "arm joint",
        )
    require(len(arms) == 27, "arms")
    drafts = table(h, "drafts")
    require(
        len(drafts) == len({(r["id"], r["arm"]) for r in drafts}) == 272,
        "draft cardinality",
    )
    for key, value in get("drafts-counts")["technical"].items():
        require(sum(x[key] == "True" for x in drafts) == value, key)
    q = table(h, "binding-replay")
    require(len(q) == 720, "question count")
    after = Counter(r["group"] for r in q if r["after"] in ("QE3", "QE4"))
    require(after == {"dev": 14, "history": 14, "T": 17}, "challenge replay")
    risk = get("safety-c07-risk-summary")
    require(
        sum(sum(x.values()) for x in risk["by_label"].values()) == 3352
        and not risk["by_label"]["danger"].get("AUTO_PASS"),
        "safety",
    )
    require(len(table(h, "safety-c01-candidate-ledger")) == 437, "candidate audit")
    require(len(table(h, "trial-ablation")) == 12 * (15 * 3 + 2), "ablation design")
    require(len(table(h, "trial-quality")) == 120 * 9 + 12 * 6, "article panel")
    return {
        "verified": True,
        "arms": len(arms),
        "rows": len(answers),
        "drafts": len(drafts),
        "after": after,
        "primary": actual["primary"],
    }


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1])), allow_nan=False))
