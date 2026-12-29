"""Audit specialist models and rehearse feedback in an isolated research directory."""

import argparse
from collections import Counter, defaultdict
from itertools import combinations
from pathlib import Path
from statistics import mean

from geo.studio.v4_reward import estimate, read_model
from scripts.bt2_rank_audit import HIST_DIGEST, read, save, write
from scripts.bt2_rank_verify import table
from scripts.fix001_feedback_lifecycle import cases, graph
from scripts.rd3_runner import file_hash

DEFAULT_PUBLIC = Path("research/review/core-breakthrough002")
DEFAULT_BASE = Path("D:/gpt/outputs")


def model_inventory(base):
    local = next(base.glob("GEO-ENGINE-V3/15_*"))
    hub = Path("research/review/engine-v3-c")
    index = read(local / "artifact-index.json")
    assert index["state"] == "SHADOW" and index["version"] == "V3-research-1"
    assert all(
        file_hash(local / file) == sha for file, sha in index["artifacts"].items()
    )
    manifest = read(local / "fit.json")
    assert manifest == read(hub / "fit.json") and manifest["production_updates"] == 0
    weak = table(local / "weak3.csv")
    assert weak == table(hub / "weak3.csv")
    learning = table(local / "M03.csv")
    assert learning == table(hub / "M03.csv")
    comparisons = table(local / "metrics.csv")
    assert comparisons == table(hub / "metrics.csv")
    ranking = table(local / "ranking.csv")
    assert ranking == table(hub / "ranking.csv")
    rows = []
    for name, duty, features in (
        ("M01", "查询意图", "问题与首尾字特征"),
        ("M02", "文章诊断", "正文段首句首句尾及设计问题"),
    ):
        stats = [r for r in weak if r["task"] == name]
        common = {tuple(int(r[k]) for k in ("n", "groups")) for r in stats}
        ((n, groups),) = common
        usable = [r for r in stats if int(r["positive"])]
        fitted = sum(0 < int(r["positive"]) < n for r in stats)
        rows.append(
            {
                "model": name,
                "duty": duty,
                "artifact": name + ".joblib",
                "verified": 1,
                "estimator": "字符TF-IDF与多标签逻辑回归",
                "data": "V2开发文章的确定性规则弱标",
                "families": groups,
                "positions": n,
                "features": features,
                "objective": f"{fitted}/{len(stats)}个非常数标签",
                "benchmark": "弱标有正例类别宏F1",
                "value": mean(float(r["f1"]) for r in usable),
                "reference": None,
                "state": "SHADOW",
                "code": "scripts/engine_v3_weak.py",
            }
        )
    folds = defaultdict(list)
    for r in learning:
        folds[r["policy"]].append(r)
    clf, qa, pair = (folds[k] for k in ("classifier", "fixed_qa", "ranker"))
    assert len(clf) == len(qa) == len(pair) == 110
    for k in ("positive", "harm"):
        assert sum(int(r[k]) for r in clf) == sum(int(r[k]) for r in qa)
        assert sum(int(r[k]) for r in clf) == sum(int(r[k]) for r in pair)
    rows.append(
        {
            "model": "M03",
            "duty": "策略适用性",
            "artifact": "M03.joblib",
            "verified": 1,
            "estimator": "逻辑分类与成对逻辑回归",
            "data": "V3开发组首个策略级试稿",
            "families": len(clf),
            "positions": sum(int(r["methods"]) for r in clf),
            "features": "诊断与检索合计12列",
            "objective": "稿件收益为正及同族偏好",
            "benchmark": "正收益选择次数",
            "value": sum(int(r["positive"]) for r in clf),
            "reference": sum(int(r["positive"]) for r in qa),
            "state": "SHADOW",
            "code": "scripts/engine_v3_m03.py",
        }
    )
    ma = {r["model"]: r for r in comparisons}
    rn = {r["policy"]: r for r in ranking}
    rows.extend(
        (
            {
                "model": "M04",
                "duty": "收益预测",
                "artifact": "M04-M05.joblib",
                "verified": 1,
                "estimator": "岭回归、Huber、梯度提升及两阶段回归",
                "data": "V3开发组按文章族五折",
                "families": manifest["families"],
                "positions": int(ma["two_stage"]["n"]),
                "features": "编辑前12列、生成后18列、检索后20列",
                "objective": "候选相对原稿答案与引用变化均值",
                "benchmark": "两阶段MAE",
                "value": float(ma["two_stage"]["mae"]),
                "reference": float(ma["zero"]["mae"]),
                "state": "SHADOW",
                "code": "scripts/engine_v3_models.py",
            },
            {
                "model": "M05",
                "duty": "候选排序",
                "artifact": "M04-M05.joblib",
                "verified": 1,
                "estimator": "成对逻辑回归、BT、成对梯度提升",
                "data": "V3开发组按文章族五折",
                "families": manifest["families"],
                "positions": manifest["pairs"],
                "features": "20个成对差分特征",
                "objective": "同族非平局偏好",
                "benchmark": "成对树平均净收益",
                "value": float(rn["pairtree"]["gain"]),
                "reference": float(rn["short"]["gain"]),
                "state": "SHADOW",
                "code": "scripts/engine_v3_models.py",
            },
        )
    )
    return rows


def partitions(rows):
    groups = defaultdict(list)
    assigned = {}
    for r in rows:
        name = r["family"]
        split = r["split"]
        if assigned.setdefault(name, split) != split:
            raise ValueError("training family crosses a split")
        groups[split, name].append(r)
    if Counter(assigned.values()) != {"train": 72, "calibrate": 18, "test": 30}:
        raise ValueError("split counts differ from frozen design")
    return {
        split: {k: g for (p, k), g in groups.items() if p == split}
        for split in ("train", "calibrate", "test")
    }


def relative_strata(training):
    """Family-weighted shrinkage over within-family changes relative to fixed short."""
    family_effect = defaultdict(list)
    all_families = []
    for group in training.values():
        fixed = next(
            (r for r in group if r["arm"] == "A3" and r["y"] is not None), None
        )
        if not fixed:
            continue
        effects = defaultdict(list)
        for r in group:
            if r["arm"] not in ("A0", "A3") and r["y"] is not None:
                effects[r["operation"]].append(r["y"] - fixed["y"])
        compact = {op: mean(g) for op, g in effects.items()}
        if compact:
            all_families.append(mean(compact.values()))
        for op, val in compact.items():
            family_effect[op].append(val)
    parent = mean(all_families) if all_families else 0.0
    return {
        op: {
            "family_count": len(values),
            "shrunk": (sum(values) + 12 * parent) / (len(values) + 12),
        }
        for op, values in family_effect.items()
    }


def retrospective(fit):
    model = read_model(fit / "reward-model.json", HIST_DIGEST)
    data = partitions(read(fit / "outcomes-local.json"))
    strata = relative_strata(data["train"])
    positions = []
    for k, group in sorted(data["test"].items()):
        by = {r["arm"]: r for r in group}
        assert len(by) == len(group) and "A0" in by
        fixed = by.get("A3", by["A0"])
        original_score = estimate(model, by["A0"]["x"])
        scores = {r["arm"]: estimate(model, r["x"]) for r in group}
        b9 = max(
            group,
            key=lambda r: (
                scores[r["arm"]]["rank"] - original_score["rank"],
                r["arm"] == "A0",
            ),
        )
        hurdle = max(
            group,
            key=lambda r: (
                scores[r["arm"]]["expected_gain"] if r["arm"] != "A0" else 0.0,
                r["arm"] == "A0",
            ),
        )

        def prior(r):
            if r["arm"] == "A3":
                return 0.0
            if r["arm"] == "A0":
                return -1.0
            return strata.get(r["operation"], {"shrunk": -1.0})["shrunk"]

        if fixed["arm"] == "A3":
            shrink = max(group, key=lambda r: (prior(r), r["arm"] == "A3"))
            rank_gap = scores[b9["arm"]]["rank"] - scores["A3"]["rank"]
            fusion = b9 if rank_gap > 0 and prior(b9) > 0 else fixed
        else:
            shrink = fusion = fixed
        complete = "A3" in by and all(r["y"] is not None for r in group)
        for name, r in (
            ("NO_OP", by["A0"]),
            ("FIXED_SHORT", fixed),
            ("B9", b9),
            ("HURDLE", hurdle),
            ("SHRUNK_RELATIVE", shrink),
            ("SHRUNK_AND_B9", fusion),
        ):
            positions.append(
                {
                    "family": k,
                    "method": name,
                    "arm": r["arm"],
                    "operation": r["operation"],
                    "y": r["y"],
                    "delta_vs_fixed": r["y"] - fixed["y"]
                    if r["y"] is not None and fixed["y"] is not None and "A3" in by
                    else None,
                    "complete_pool": int(complete),
                    "provenance": "V3_HISTORICAL_DEVELOPMENT",
                    "recommendation_eligible": "UNKNOWN",
                }
            )
    assert len({r["family"] for r in positions}) == 30
    totals = []
    for method in sorted({r["method"] for r in positions}):
        selected = [r for r in positions if r["method"] == method]
        a = [r for r in selected if r["complete_pool"]]
        totals.append(
            {
                "method": method,
                "complete": len(a),
                "incomplete": len(selected) - len(a),
                "scored_selection": sum(r["y"] is not None for r in selected),
                "avg": mean(r["y"] for r in a),
                "relative_avg": mean(r["delta_vs_fixed"] for r in a),
                "win": sum(r["delta_vs_fixed"] > 0 for r in a),
                "loss": sum(r["delta_vs_fixed"] < 0 for r in a),
                "tie": sum(r["delta_vs_fixed"] == 0 for r in a),
            }
        )
    return positions, totals, strata


def substantive_pairs(rows):
    """Count measurable short/strategy choices without accepting a training label."""
    if not rows or any("substantive" not in r for r in rows):
        raise ValueError("substantive flag required; unknown cannot be counted as zero")
    groups = defaultdict(dict)
    fact = {}
    for r in rows:
        if r.get("substantive") != "1" or (
            r["recommendable"],
            r["changed"],
            r["parsed"],
        ) != ("1", "1", "1"):
            continue
        f = r["cohort"], r["family"]
        body = r["variant_id"]
        value = int(r["adopted"]), int(r["correct"])
        key = *f, r["role"], body
        if fact.setdefault(key, value) != value:
            raise ValueError("same variant yields conflicting receipts")
        versions = groups[f].setdefault(body, {})
        versions[r["role"]] = value
    result = []
    for cohort in sorted({r["cohort"] for r in rows}):
        primary, dual, unequal, families, competing = 0, 0, 0, 0, 0
        for (c, _), versions in groups.items():
            if c != cohort:
                continue
            families += any("0" in v for v in versions.values())
            competing += sum("0" in v for v in versions.values()) >= 2
            for a, b in combinations(versions.values(), 2):
                if "0" not in a or "0" not in b:
                    continue
                primary += 1
                unequal += a["0"] != b["0"]
                dual += "1" in a and "1" in b
        result.append(
            {
                "cohort": cohort,
                "families": len({r["family"] for r in rows if r["cohort"] == cohort}),
                "measurable_substantive_families": families,
                "competing_families": competing,
                "measurable_pairs": primary,
                "unequal_pairs": unequal,
                "cross_query_pairs": dual,
                "new_training_rows": 0,
                "safety_gold": "NO_INDEPENDENT_HUMAN_GOLD",
            }
        )
    return result


def replay(base, out):
    from scripts.v4_update import run

    fit = next(base.glob("GEO-ENGINE-V4/18_*/fit"))
    old = next(base.glob("GEO-ENGINE-V4/26_*/verified"))
    run(base, fit, out)
    for file in ("v4-update.json", "v4-versions.csv", "v4-feedback.csv"):
        assert file_hash(out / file) == file_hash(old / file), file
    versions = table(out / "v4-versions.csv")
    valid = [r for r in read(fit / "outcomes-local.json") if r["split"] == "calibrate"]
    initial = None
    rows = []
    for i, r in enumerate(versions):
        tag = r["tag"]
        model = read_model(out / "shadow" / (tag + ".json"), r["digest"])
        out_rows = [estimate(model, x["x"]) for x in valid]
        if initial is None:
            initial = out_rows
        same = sum(a == b for a, b in zip(initial, out_rows, strict=True))
        rows.append(
            {
                "step": i,
                "tag": tag,
                "mae": float(r["mae"]),
                "pairs": int(r["pairs"]),
                "positions": len(out_rows),
                "restore_equal": same,
                "production": 0,
            }
        )
    assert [r["restore_equal"] for r in rows if r["tag"] == "initial"] == [80] * 3
    assert (out / "shadow/shadow-pointer.txt").read_text() == "initial"
    return rows


def run(base, out, life, public, holdout=None):
    for folder in (out, life, public):
        folder.mkdir(exist_ok=True, parents=True)
    assert out.resolve().is_relative_to((base / "GEO-CORE-BREAKTHROUGH-002").resolve())
    assert life.resolve().is_relative_to((base / "GEO-CORE-BREAKTHROUGH-002").resolve())
    fit = next(base.glob("GEO-ENGINE-V4/18_*/fit"))
    cards = model_inventory(base)
    choices, stats, prior = retrospective(fit)
    quality = substantive_pairs(
        table(Path("research/review/engine-v4-fix001/fix09-scores.csv"))
    )
    if holdout:
        # Separate audit input only. The fitter and research replay above never see this path.
        output = substantive_pairs(table(holdout))
        write(out / "bt13-new-holdout-local.csv", output)
    outcomes = replay(base, out / "shadow-replay")
    edges, faults = graph(), cases()
    for file, dest, rows in (
        ("model-inventory", out, cards),
        ("historical-picked", out, choices),
        ("historical-metrics", out, stats),
        ("substantive-readiness", out, quality),
        ("rollback", life, outcomes),
        ("transitions", life, edges),
        ("faults", life, faults),
    ):
        for location in (dest, public):
            write(location / f"bt13-{file}.csv", rows)
    summary = {
        "production_updates": 0,
        "new_training_rows": 0,
        "raw_labels_published": 0,
        "historical_only": True,
        "cross_query_training": "NO",
        "strata_prior": prior,
        "graph_cases": len(edges),
        "edges": sum(r["edge"] for r in edges),
        "faults_checked": len(faults),
        "feedback_status": read(out / "shadow-replay/v4-update.json"),
    }
    for location in (out, public):
        save(location / "bt13-learning.json", summary)
    print(stats, quality, outcomes, flush=True)


if __name__ == "__main__":
    parse = argparse.ArgumentParser()
    for f in ("base", "out", "life", "public"):
        parse.add_argument(f, type=Path)
    parse.add_argument("--holdout", type=Path)
    run(**vars(parse.parse_args()))
