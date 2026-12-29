"""Independent standard-library recount of the three frozen BT005 comparisons."""

import csv
import hashlib
import io
import json
import math
import random
import sys
from pathlib import Path


def recount(src):
    data = {}
    families = [f"V{i:03}" for i in range(61, 181)]
    arms = ["A", "B", "C", "D", "E", "NO_OP", "FIXED", "CHEAP", "OLD"]
    raw = Path(src).read_bytes()
    with io.StringIO(raw.decode("utf-8-sig"), newline="") as f:
        for r in csv.DictReader(f):
            k = (r["id"], r["arm"], r["view"])
            if (
                k in data
                or r["q"] != "3"
                or r["id"] not in families
                or r["arm"] not in arms
                or r["view"] not in ("raw", "common", "product")
            ):
                raise ValueError("recount panel mismatch")
            for field in (
                "observed",
                "safe",
                "changed",
                "review",
                "retained",
                "strict",
                "correct",
                "cited",
            ):
                hidden = (
                    field in ("strict", "correct", "cited") and r["observed"] == "0"
                )
                if r[field] not in (("",) if hidden else ("0", "1")):
                    raise ValueError("recount missingness mismatch")
            if r["strict"] == "1" and (r["correct"] != "1" or r["cited"] != "1"):
                raise ValueError("inconsistent strict endpoint")
            data[k] = (r["observed"] == "1", r["strict"] == "1", r["safe"] == "1")
    if len(data) != 3240:
        raise ValueError("recount incomplete grid")
    comparisons = {}
    deltas = {}
    for other in ("C", "NO_OP", "FIXED"):
        diffs = []
        left = right = lm = rm = observed = complete_net = 0
        for family in families:
            a, b, c = data[family, "E", "product"]
            d, e, f = data[family, other, "product"]
            first = int(a and b and c)
            second = int(d and e and f)
            left += first
            right += second
            lm += int(not a and c)
            rm += int(not d and f)
            diffs.append(first - second)
            if a and d:
                observed += 1
                complete_net += first - second
        wins = diffs.count(1)
        losses = diffs.count(-1)
        m = wins + losses
        prob = min(
            1.0, sum(math.comb(m, k) for k in range(min(wins, losses) + 1)) * 2 / (2**m)
        )
        comparisons[other] = {
            "e": left,
            "comparator": right,
            "wins": wins,
            "losses": losses,
            "ties": 120 - m,
            "delta": (left - right) / 120,
            "relative": (left - right) / right if right else None,
            "complete_n": observed,
            "complete_delta": complete_net / observed if observed else None,
            "lower_missing": (left - right - rm) / 120,
            "upper_missing": (left - right + lm) / 120,
            "exact_p": prob,
        }
        deltas[other] = diffs
    prior = 0
    for j, k in enumerate(sorted(comparisons, key=lambda k: comparisons[k]["exact_p"])):
        prior = max(prior, min(1.0, (3 - j) * comparisons[k]["exact_p"]))
        comparisons[k]["holm_p"] = prior
    rng = random.Random(5271)
    draws = {k: [] for k in comparisons}
    for _ in range(10000):
        sample = rng.choices(range(120), k=120)
        for key, v in deltas.items():
            draws[key].append(sum(v[i] for i in sample) / 120)
    for key, values in draws.items():
        values.sort()
        for name, p in (("ci_low", 0.025), ("ci_high", 0.975)):
            pos = p * 9999
            j = math.floor(pos)
            comparisons[key][name] = values[j] + (pos - j) * (values[j + 1] - values[j])
    return {
        "sha256": hashlib.sha256(raw).hexdigest(),
        "primary": comparisons,
    }


def differences(actual, expected):
    diff = []
    if actual["sha256"] != expected["sha256"]:
        diff.append("sha256")
    checks = expected["primary"]
    if set(actual["primary"]) != set(checks):
        return [*diff, "comparators"]
    for name, metrics in actual["primary"].items():
        for field, value in metrics.items():
            match = checks[name].get(field)
            if (
                field not in checks[name]
                or (value is None) != (match is None)
                or value is not None
                and (
                    type(match) not in (int, float)
                    or not math.isclose(value, match, rel_tol=1e-10, abs_tol=0.0)
                )
            ):
                diff.append(name + "." + field)
    return diff


if __name__ == "__main__":
    values = recount(sys.argv[1])
    if len(sys.argv) > 2:
        values["differences"] = differences(
            values, json.loads(Path(sys.argv[2]).read_text(encoding="utf8"))
        )
    print(json.dumps(values, allow_nan=False))
    if values.get("differences"):
        raise SystemExit(1)
