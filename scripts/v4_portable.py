"""Standard library replication from anonymous rows, without credentials or model files."""

import csv
import json
from collections import Counter
from math import comb
from pathlib import Path
from statistics import mean


def verify(ok, name):
    if not ok:
        raise ValueError(name)


def exact(w, l):
    n = w + l
    return min(1.0, 2 * sum(comb(n, j) for j in range(min(w, l) + 1)) / 2**n)


def compute(p):
    def load(name):
        with (p / (name + ".csv")).open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    votes = load("review-votes")
    main = [r for r in votes if r["repeat"] == "0"]
    verify(
        len(votes) == 121 and len({r["id"] for r in main}) == len(main) == 109,
        "review panel",
    )
    old = load("oava-conflicts")
    verify(
        len(old) == len({(r["family"], r["idx"]) for r in old}) == 2253,
        "proof identities",
    )
    stress = load("oava-stress")
    verify(len({r["id"] for r in stress}) == len(stress) == 1250, "stress ids")
    templates = {}
    for r in stress:
        verify(
            templates.setdefault(r["template"], r["split"]) == r["split"],
            "template overlap",
        )
    preds = [r for r in load("v4-predictions") if r["arm"] != "A0" and r["y"] != ""]
    verify(len(preds) == 98, "available edited observations")
    rows = load("trial-scores")
    ledger = {}
    for r in rows:
        key = r["queue"], r["model"], r["family"], r["role"]
        arms = ledger.setdefault(key, {})
        verify(r["arm"] not in arms, "duplicate arm")
        verify(
            r["adopted"] == "0"
            or all(
                r[k] == "1"
                for k in ["parsed", "correct", "target", "supported", "fact"]
            ),
            "unsupported adoption",
        )
        arms[r["arm"]] = int(r["adopted"])
    verify(all(len(a) == 29 for a in ledger.values()), "incomplete alternatives")
    comparisons = []
    for group, model, n in [
        ("main", "qwen25_15b", 260),
        ("supplement", "qwen25_15b", 40),
        ("main", "qwen3_8b", 36),
    ]:
        pairs = [
            a for (g, m, _, i), a in ledger.items() if (g, m, i) == (group, model, "0")
        ]
        verify(len(pairs) == n, "first question")
        for other in ("A0", "A3", "rawGEO", "V3"):
            delta = Counter(a["V4"] - a[other] for a in pairs)
            comparisons.append(
                {
                    "group": group,
                    "model": model,
                    "vs": other,
                    "n": n,
                    "v4": sum(a["V4"] for a in pairs),
                    "baseline": sum(a[other] for a in pairs),
                    "win": delta[1],
                    "loss": delta[-1],
                    "tie": delta[0],
                    "p": exact(delta[1], delta[-1]),
                }
            )
    return {
        "reviews": Counter(r["E"] for r in main),
        "joint": sum(int(r["joint"]) for r in old),
        "proved": sum(r["oava"] == "AUTO_PASS" for r in old),
        "stress": Counter(
            r["label"] + "." + r["oava"] for r in stress if r["split"] == "test"
        ),
        "mae": {
            k: mean(abs(float(r[k]) - float(r["y"])) for r in preds)
            for k in ("zero", "hurdle")
        },
        "comparisons": comparisons,
    }


if __name__ == "__main__":
    print(
        json.dumps(
            compute(Path(__file__).resolve().parents[1] / "research/review/engine-v4"),
            indent=2,
        )
    )
