"""Audit held-out metrics and replay only the original, version-pinned shadow update."""

import math
import sys
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from statistics import mean

from geo.studio.engine_v4_review import digest
from geo.studio.v4_reward import estimate, read_model
from scripts.bt_history import read, table, write
from scripts.rd3_runner import file_hash, freeze

HUB = Path("research/review/engine-v4-fix001")
PREV = HUB.parent / "engine-v4"


def quality(rows):
    families = defaultdict(list)
    owners = {}
    ids = set()
    for row in rows:
        k = row["family"]
        identity = (k, row["arm"])
        if identity in ids:
            raise ValueError("duplicate family arm")
        ids.add(identity)
        if owners.setdefault(row["request"], k) != k:
            raise ValueError("request leakage")
        if row["y"] is not None and (
            type(row["y"]) not in (float, int)
            or not math.isfinite(row["y"])
            or abs(row["y"]) > 1
            or row["parsed"] != 1
        ):
            raise ValueError("invalid observation")
        families[k].append(row)
    result = []
    for k, g in sorted(families.items()):
        if len({r["split"] for r in g}) != 1 or sum(r["arm"] == "A0" for r in g) != 1:
            raise ValueError("split or origin")
        base = next(r for r in g if r["arm"] == "A0")
        edits = [r for r in g if r["arm"] != "A0"]
        valid = [r for r in edits if r["y"] is not None]
        for row in edits:
            observed = bool(row["parsed"] and base["parsed"])
            if observed != (row["y"] is not None):
                raise ValueError("imputed or missing target")
            if (
                observed
                and row["y"]
                != (row["correct"] - base["correct"] + row["strict"] - base["strict"])
                / 2
            ):
                raise ValueError("target drift")
        pairs = [
            (x, y) for x, y in combinations(valid, 2) if x["request"] != y["request"]
        ]
        observed_requests = {}
        for r in valid:
            if observed_requests.setdefault(r["request"], r["y"]) != r["y"]:
                raise ValueError("inconsistent replay")
        unique = list(combinations(observed_requests.values(), 2))
        result.append(
            {
                "family": k,
                "unique_request_pairs": len(unique),
                "unique_unequal": sum(x != y for x, y in unique),
                "split": g[0]["split"],
                "edits": len(edits),
                "observed": len(valid),
                "nonzero": sum(x["y"] != 0 for x in valid),
                "unchanged_request": sum(
                    x["request"] == base["request"] for x in edits
                ),
                "distinct_requests": len({x["request"] for x in g}),
                "comparisons": len(pairs),
                "unequal": sum(x["y"] != y["y"] for x, y in pairs),
                "unequal_different_ops": sum(
                    x["y"] != y["y"] and x["operation"] != y["operation"]
                    for x, y in pairs
                ),
                "business_feedback": sum(x["business"] is not None for x in valid),
            }
        )
    return result


def independent_models(rows):
    groups = defaultdict(list)
    for r in rows:
        groups[r["family"]].append(r)
    edits = [r for r in rows if r["arm"] != "A0" and r["y"] != ""]
    result = []
    for key in (
        "zero",
        "empirical_bayes",
        "M04",
        "hurdle",
        "original",
        "fixed",
        "rule",
        "M05",
        "pair_lr",
        "bt",
    ):
        left = []
        correct = []
        for g in groups.values():
            if any(r["y"] == "" for r in g):
                continue
            choice = max(g, key=lambda v: (float(v[key]), v["arm"] == "A0"))
            left.append(float(choice["y"]))
            for a, b in combinations(g, 2):
                dy = float(a["y"]) - float(b["y"])
                if dy:
                    sign = dy * (float(a[key]) - float(b[key]))
                    correct.append(1 if sign > 0 else 0.5 if sign == 0 else 0)
        result.append(
            {
                "method": key,
                "edits": len(edits),
                "mae": mean(abs(float(x["y"]) - float(x[key])) for x in edits)
                if key in ("zero", "empirical_bayes", "M04", "hurdle")
                else None,
                "complete": len(left),
                "net": mean(left),
                "pairs": len(correct),
                "accuracy": mean(correct),
            }
        )
    return result


def audit(base, out):
    from scripts.v4_hurdle import observations, split_families

    fit = next(base.glob("GEO-ENGINE-V4/18_*/fit"))
    old = next(base.glob("GEO-ENGINE-V4/26_*/verified"))
    source = fit / "outcomes-local.json"
    assert file_hash(source) == read(old / "scope-local.json")["source"]
    rows = read(source)
    assert observations(base) == rows
    parts = split_families(r["family"] for r in rows)
    assert all(parts[r["family"]] == r["split"] for r in rows)
    summary = quality(rows)
    assert Counter(r["split"] for r in summary) == {
        "train": 72,
        "calibrate": 18,
        "test": 30,
    }
    tests = table(PREV / "v4-predictions.csv")
    assert tests == table(fit / "v4-predictions.csv")
    labels = {(r["family"], r["arm"]): r["y"] for r in rows if r["split"] == "test"}
    assert {
        (r["family"], r["arm"]): float(r["y"]) if r["y"] else None for r in tests
    } == labels
    results = independent_models(tests)
    error = {r["model"]: r for r in table(PREV / "v4-errors.csv")}
    rank = {r["policy"]: r for r in table(PREV / "v4-ranking.csv")}
    for m in results:
        key = m["method"]
        if m["mae"] is not None:
            assert math.isclose(m["mae"], float(error[key]["mae"]), abs_tol=1e-12)
        if key in rank:
            assert math.isclose(
                m["net"], float(rank[key]["observed_net"]), abs_tol=1e-12
            )
            assert math.isclose(
                m["accuracy"], float(rank[key]["pair_accuracy"]), abs_tol=1e-12
            )
    for dest in (HUB, out):
        write(dest / "fix11-quality.csv", summary)
        write(dest / "fix11-models.csv", results)
    stat = {
        k: sum(r[k] for r in summary)
        for k in summary[0]
        if k not in ("family", "split")
    }
    stat.update(
        rows=len(rows),
        families=len(summary),
        multi_observed=sum(r["observed"] >= 2 for r in summary),
        with_preference=sum(r["unequal"] > 0 for r in summary),
        with_op_preference=sum(r["unequal_different_ops"] > 0 for r in summary),
        fresh_training=0,
        production_updates=0,
        human_safety_labels=0,
        decision="SHADOW_REPLAY_ONLY",
    )
    freeze(
        out,
        {
            "history-v2.json": stat,
            "history-pin.json": {
                "source": file_hash(source),
                "policy": digest(read(HUB / "fix11-policy.json")),
            },
        },
    )
    print(stat, flush=True)


def replay(base, out):
    from scripts.v4_update import run

    fit = next(base.glob("GEO-ENGINE-V4/18_*/fit"))
    old = next(base.glob("GEO-ENGINE-V4/26_*/verified"))
    assert read(out / "history-pin.json") == {
        "source": file_hash(fit / "outcomes-local.json"),
        "policy": digest(read(HUB / "fix11-policy.json")),
    }
    assert read(out / "history-v2.json")["decision"] == "SHADOW_REPLAY_ONLY"
    assert out.resolve().is_relative_to((base / "GEO-V4-FIX-001").resolve())
    run(base, fit, out / "replay")
    rerun = out / "replay"
    orig = table(old / "v4-versions.csv")
    assert orig == table(rerun / "v4-versions.csv") == table(PREV / "v4-versions.csv")
    assert read(old / "v4-update.json") == read(rerun / "v4-update.json")
    assert table(old / "v4-feedback.csv") == table(rerun / "v4-feedback.csv")
    assert (rerun / "shadow/shadow-pointer.txt").read_text(encoding="utf8") == "initial"
    validation = [
        r for r in read(fit / "outcomes-local.json") if r["split"] == "calibrate"
    ]
    comparison = []
    predictions = []
    for i, r in enumerate(orig):
        p = rerun / "shadow" / (r["tag"] + ".json")
        assert file_hash(p) == file_hash(old / "shadow" / p.name) == r["digest"]
        model = read_model(p, r["digest"])
        y = [estimate(model, x["x"]) for x in validation]
        assert digest(y) == r["outputs"]
        predictions.append(y)
        comparison.append(
            {
                "step": i,
                "version": r["tag"],
                "mae": float(r["mae"]),
                "pairs": int(r["pairs"]),
                "accuracy": float(r["accuracy"]),
                "complete_outputs": len(y),
                "same_as_initial": sum(
                    a == b for a, b in zip(y, predictions[0], strict=True)
                ),
                "production": False,
            }
        )
    assert (
        predictions[0] == predictions[2] == predictions[-1]
        and predictions[1] != predictions[0]
    )
    for dest in (out, HUB):
        write(dest / "fix11-rollback.csv", comparison)
    print(comparison)


if __name__ == "__main__":
    base, out = map(Path, sys.argv[1:3])
    {"audit": audit, "replay": replay}[sys.argv[3]](base, out)
