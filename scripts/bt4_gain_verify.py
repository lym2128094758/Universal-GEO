"""Independent standard-library replay of public BT004-C outcomes and allocations."""

import csv
import json
import math
import sys
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean, variance


def read(folder, name):
    with (folder / ("gain-" + name + ".csv")).open(
        encoding="utf-8-sig", newline=""
    ) as stream:
        return list(csv.DictReader(stream))


def check(ok, why):
    if not ok:
        raise ValueError(why)


def discrimination(pairs):
    grouped = defaultdict(list)
    for p, y in pairs:
        grouped[p].append(y)
    n = sum(y for p, y in pairs)
    neg = len(pairs) - n
    true = seen = 0
    auc = ap = 0.0
    for p, g in sorted(grouped.items(), reverse=True):
        pos = sum(g)
        false = len(g) - pos
        auc += pos * (neg - (seen - true) - 0.5 * false)
        true += pos
        seen += len(g)
        ap += pos * true / seen
    return auc / n / neg, ap / n


def verify(folder, source=Path("research/review/core-breakthrough003")):
    folder = Path(folder)
    s = json.loads((folder / "gain-summary.json").read_text(encoding="utf8"))
    obs = read(source, "observations")
    eligible = {
        (r["family"], r["id"], r["role"]): r for r in obs if r["eligible"] == "1"
    }
    pred = read(folder, "predictions")
    check(len(obs) == 2549 and len({r["request"] for r in obs}) == 1787, "archive size")
    check(
        len(pred) == 976
        and {(r["family"], r["id"], "0") for r in pred}
        == {k for k in eligible if k[-1] == "0"},
        "prediction coverage",
    )
    check(not s["production"] and not s["independent_validation"], "scope")
    for r in pred:
        check(
            r["label"] == eligible[r["family"], r["id"], "0"]["adopted"]
            and int(r["fold"]) == int(r["family"][1:]) % 10 // 2,
            "fold or gold drift",
        )
    for metric in read(folder, "scores"):
        cohort = metric["cohort"]
        pairs = [
            (float(r[metric["model"]]), int(r["label"]))
            for r in pred
            if cohort == "ALL" or r["family"].startswith(cohort)
        ]
        check(
            all(0 <= p <= 1 for p, y in pairs) and len(pairs) == int(metric["n"]),
            "probability",
        )
        auc, ap = discrimination(pairs)
        for name, value in (
            ("auroc", auc),
            ("auprc", ap),
            ("brier", mean((p - y) ** 2 for p, y in pairs)),
        ):
            check(math.isclose(value, float(metric[name]), abs_tol=1e-10), name)
    increments = read(folder, "increments")
    intervals = read(folder, "uncertainty")
    check(
        len(increments) == 676 and len(intervals) == 976,
        "prediction uncertainty coverage",
    )
    check(
        all(
            0 <= float(r["p_low"]) <= float(r["p_high"]) <= 1
            and float(r["delta_low"]) <= float(r["delta_high"])
            and (
                r["id"] != "noop"
                or float(r["delta_low"]) == float(r["delta_high"]) == 0
            )
            for r in intervals
        ),
        "conditional bootstrap",
    )
    by_id = {(r["family"], r["id"]): r for r in pred}
    for r in increments:
        a = by_id[r["family"], "noop"]
        b = by_id[r["family"], r["id"]]
        check(int(b["label"]) - int(a["label"]) == int(r["strict_delta"]), "gain label")
        for k in ("ridge", "tree", "pair", "bayes", "staged", "chain", "zero", "prior"):
            check(
                math.isclose(float(b[k]) - float(a[k]), float(r[k]), abs_tol=1e-10),
                "gain contrast",
            )
    for row in read(folder, "discrimination"):
        sub = [
            r
            for r in increments
            if row["cohort"] == "ALL" or r["family"].startswith(row["cohort"])
        ]
        for endpoint, sgn in (("gain", 1), ("loss", -1)):
            auc, ap = discrimination(
                [
                    (sgn * float(r[row["model"]]), int(int(r["strict_delta"]) == sgn))
                    for r in sub
                ]
            )
            check(
                math.isclose(auc, float(row["auroc_" + endpoint]), abs_tol=1e-10)
                and math.isclose(
                    ap, float(row["average_precision_" + endpoint]), abs_tol=1e-10
                ),
                "paired discrimination",
            )
    decisions = defaultdict(dict)
    for r in read(folder, "decisions"):
        k = (r["family"], r["id"], "0")
        check(
            r["family"] not in decisions[r["policy"]]
            and k in eligible
            and eligible[k]["adopted"] == r["strict"],
            "decision eligibility",
        )
        check(
            eligible.get((k[0], k[1], "1"), {}).get("adopted", "") == r["secondary"],
            "secondary linkage",
        )
        decisions[r["policy"]][r["family"]] = r
    for row in read(folder, "value"):
        g = decisions[row["policy"]]
        base = decisions[row["baseline"]]
        check(len(g) == len(base) == 300, "decision coverage")
        selected = [
            r
            for f, r in g.items()
            if row["cohort"] == "ALL" or f.startswith(row["cohort"])
        ]
        changes = [
            int(r["strict"]) - int(base[r["family"]]["strict"]) for r in selected
        ]
        check(
            len(selected) == int(row["n"])
            and sum(int(r["strict"]) for r in selected) == int(row["strict"])
            and changes.count(-1) == int(row["loss"])
            and changes.count(1) == int(row["win"]),
            "paired value",
        )
    for name, total in (
        ("original", 31),
        ("B9", 37),
        ("cheap_layout", 51),
        ("safe_short", 35),
        ("conservative", 50),
    ):
        check(
            sum(int(r["strict"]) for r in decisions[name].values()) == total,
            "historical policy drift",
        )
    stages = read(folder, "stages")
    check(len(stages) == len(obs), "stage denominator")
    for r, a in zip(stages, obs, strict=True):
        check(
            not r["R"]
            and r["request"] == a["request"]
            and r["K"] == a["packed_target"]
            and r["S"] == a["joint"]
            and r["A"] == a["correct"]
            and int(r["V"]) == int(a["target"]) * int(a["supported"]),
            "stage mapping",
        )
    pp = read(folder, "pairs")
    changed = [r for r in pp if int(r["strict_delta"])]
    check(
        len(pp) == 1046
        and len(changed) == 126
        and Counter(int(r["strict_delta"]) * int(r["proxy_sign"]) for r in changed)
        == {1: 10, -1: 23, 0: 93},
        "mismatch counts",
    )
    draws = read(folder, "draw")
    for summary in read(folder, "sampling"):
        subset = [
            r
            for r in draws
            if r["method"] == summary["method"] and r["budget"] == summary["budget"]
        ]
        check(
            len(subset)
            == len({r["request"] for r in subset})
            == int(summary["budget"]),
            "deduplication",
        )
        strata = defaultdict(list)
        for r in subset:
            check(
                int(r["family"][1:]) % 5
                and 0 < float(r["pi"]) <= 1
                and math.isclose(float(r["pi"]), int(r["n"]) / int(r["N"])),
                "pilot or probability",
            )
            strata[r["stratum"]].append(r)
        total = var = 0
        for g in strata.values():
            n = len(g)
            N = int(g[0]["N"])
            ys = [int(r["y"]) for r in g]
            check(n == int(g[0]["n"]), "allocation")
            total += N * mean(ys)
            var += N**2 * (1 - n / N) * variance(ys) / n
        check(
            math.isclose(total / int(summary["population"]), float(summary["first"]))
            and math.isclose(
                var / int(summary["population"]) ** 2, float(summary["first_var"])
            ),
            "HT or variance",
        )
    lifecycle = json.loads(
        (folder / "gain-lifecycle-summary.json").read_text(encoding="utf8")
    )
    drift = read(folder, "drift")
    check(
        len(lifecycle["graph"]) == 14
        and not lifecycle["production_update"]
        and len(drift) == 1800,
        "lifecycle",
    )
    for metric in lifecycle["scenarios"]:
        g = [
            r
            for r in drift
            if r["scenario"] == metric["scenario"] and r["method"] == metric["method"]
        ]
        check(
            len(g) == 120
            and mean(int(r["false_alarm"]) for r in g) == metric["false_alarm_rate"],
            "drift",
        )
    return {
        "families": 300,
        "first": len(pred),
        "pairs": len(pp),
        "changed": len(changed),
        "models": len(s["models"]),
        "policies": len(decisions),
        "draws": len(draws),
        "drift": len(drift),
    }


if __name__ == "__main__":
    print(json.dumps(verify(Path(sys.argv[1]))))
