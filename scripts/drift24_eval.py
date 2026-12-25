"""Paired, synthetic holdout audit of the seven frozen drift monitors."""

import argparse
import csv
import json
from collections import defaultdict
from hashlib import sha256
from itertools import product
from math import pi, sin
from pathlib import Path
from random import Random
from statistics import fmean
from time import perf_counter

from geo.build_lifecycle import drift

START, END, STOP, QUIET = 20, 100, 140, 10
SEED = "geo024_v1_new_holdout"
CASES = [("none", 0)] + list(
    product(("step", "ramp", "periodic"), (-1.5, -0.5, 0.5, 1.5))
)


def score(alerts, changed, start=START, end=END, stop=STOP, quiet=QUIET):
    """Index alarms from zero. Confirmation delays count completed post-window observations."""
    if not (0 <= start < end <= stop and quiet > 0 and type(changed) is bool):
        raise ValueError("invalid window")
    if any(type(j) is not int or not 0 <= j < stop for j in alerts) or list(
        alerts
    ) != sorted(set(alerts)):
        raise ValueError("alerts must be unique, ordered indices")
    hits = [j for j in alerts if start <= j < end]
    tail = [j for j in alerts if j >= end]
    outcome = ("hit" if hits else "miss") if changed else ("fp" if hits else "clean")
    first = stable = relapsed = None
    eligible = outcome == "hit"
    if eligible:
        last = end - 1
        for alarm in [*tail, stop]:
            if first is None and alarm - last > quiet:
                first = last + quiet + 1 - end
            if alarm != stop:
                last = alarm
        if stop - 1 - last >= quiet:
            stable = last + quiet + 1 - end
        if first is not None:
            relapsed = bool(tail and tail[-1] >= end + first)
    return {
        "outcome": outcome,
        "pre_alerts": sum(j < start for j in alerts),
        "post_alerts": len(tail),
        "hit_delay": hits[0] - start if eligible else None,
        "first_quiet": first,
        "relapse": relapsed,
        "terminal_quiet": stable,
        "right_censored": stable is None if eligible else None,
    }


def ratio(a, b):
    return a / b if b else None


def summarize(rows):
    if not rows or len({row["effect"] == 0 for row in rows}) != 1:
        raise ValueError("keep control and drift denominators separate")
    if any((r["outcome"] in ("fp", "clean")) != (r["effect"] == 0) for r in rows):
        raise ValueError("contrast mismatch")
    n = len(rows)
    hits = [r for r in rows if r["outcome"] == "hit"]
    first = [r for r in hits if r["first_quiet"] is not None]
    terminal = [r for r in hits if r["terminal_quiet"] is not None]
    control = rows[0]["effect"] == 0
    detected = len(hits)
    fp = sum(r["outcome"] == "fp" for r in rows)
    relapses = sum(r["relapse"] for r in first)
    return {
        "trials": n,
        "fp": fp if control else None,
        "fp_rate": ratio(fp, n) if control else None,
        "detected": None if control else detected,
        "misses": None if control else n - detected,
        "miss_rate": None if control else ratio(n - detected, n),
        "delay_if_detected": fmean(r["hit_delay"] for r in hits) if hits else None,
        "first": None if control else len(first),
        "first_rate": ratio(len(first), detected),
        "relapsed": None if control else relapses,
        "relapsed_given_first": ratio(relapses, len(first)),
        "terminal": None if control else len(terminal),
        "terminal_rate": ratio(len(terminal), detected),
        "right_censored": None if control else detected - len(terminal),
        "terminal_delay_if_observed": fmean(r["terminal_quiet"] for r in terminal)
        if terminal
        else None,
    }


def simulate(trials):
    for noise, trial in product(("normal", "heavy"), range(trials)):
        seed = f"{SEED}/{noise}/{trial}"
        rng = Random(seed)

        def sample(rng=rng, noise=noise):
            if noise == "normal":
                return rng.gauss(0, 1)
            return rng.gauss(0, 4 if rng.random() < 0.04 else 1) / 1.6**0.5

        ref = [sample() for _ in range(80)]
        base = [sample() for _ in range(STOP)]
        for pattern, effect in CASES:
            seq = base.copy()
            for j in range(START, END):
                phase = (j - START + 1) / (END - START)
                seq[j] += effect * (
                    {"ramp": phase, "periodic": sin(4 * pi * phase)}.get(pattern, 1)
                )
            for method, result in drift.monitor(ref, seq).items():
                alerts = result["alerts"]
                yield {
                    "seed": seed,
                    "noise": noise,
                    "pattern": pattern,
                    "effect": effect,
                    "method": method,
                    "threshold": result["threshold"],
                    "alerts": json.dumps(alerts),
                    **score(alerts, effect != 0),
                }


def export_csv(path, rows):
    with path.open("x", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def tables(raw, keys):
    groups = defaultdict(list)
    for row in raw:
        groups[tuple(row[k] for k in keys)].append(row)
    return [
        dict(zip(keys, k, strict=True)) | summarize(rows)
        for k, rows in sorted(groups.items())
    ]


def run(out, trials):
    if not 1 <= trials <= 200:
        raise ValueError("bounded positive trial count required")
    out.mkdir(exist_ok=True, parents=True)
    if any(out.iterdir()):
        raise ValueError("choose an empty directory")
    start = perf_counter()
    raw = list(simulate(trials))
    elapsed = perf_counter() - start
    grouped = tables(raw, ["method", "noise", "pattern", "effect"])
    export_csv(out / "traces.csv", raw)
    export_csv(out / "groups.csv", grouped)
    ratios = []
    for k in drift.THRESHOLDS:
        subset = [r for r in raw if r["method"] == k]

        def count(pattern, effect, subset=subset):
            selected = [
                r for r in subset if (r["pattern"], r["effect"]) == (pattern, effect)
            ]
            hits = sum(r["outcome"] in ("hit", "fp") for r in selected)
            return f"{hits}/{len(selected)}"

        total = summarize([r for r in subset if r["effect"]])
        ratios.append(
            f"|{k}|"
            + "|".join(
                count(pattern, effect)
                for pattern, effect in [
                    ("none", 0),
                    ("step", 1.5),
                    ("step", -1.5),
                    ("ramp", 0.5),
                    ("ramp", -0.5),
                    ("periodic", 0.5),
                    ("periodic", -0.5),
                ]
            )
            + f"|{total['first']}/{total['detected']}|{total['relapsed']}/{total['first']}|{total['terminal']}/{total['detected']}|{total['right_censored']}|"
        )
    totals = summarize([r for r in raw if r["effect"]])
    info = {
        "source": "SYNTHETIC_LOCAL",
        "seed": SEED,
        "independent_noise_draws": 2 * trials,
        "series": len(raw) // len(drift.THRESHOLDS),
        "method_rows": len(raw),
        "groups": len(grouped),
        "seconds": round(elapsed, 3),
        "thresholds": drift.THRESHOLDS,
        "windows": [START, END, STOP],
        "quiet": QUIET,
        "pooled_method_counts": totals,
        "sha256": {
            p.name: sha256(p.read_bytes()).hexdigest()
            for p in (
                Path(__file__),
                Path(drift.__file__),
                out / "traces.csv",
                out / "groups.csv",
            )
        },
    }
    (out / "summary.json").write_text(
        json.dumps(info, ensure_ascii=False, indent=2), encoding="utf8"
    )
    doc = f"""# BUILD-024 固定阈值下的漂移与恢复复验

仅限合成损失序列。使用 {2 * trials} 组独立噪声，每组共享参考段和基线噪声，生成 {len(CASES)} 种配对条件。每个检测器独立评分。{info["series"]} 条序列共产生 {len(raw)} 条检测器轨迹，计算耗时 {elapsed:.2f} 秒。相关轨迹不能当作独立实验，未调参、未改动工作台阈值。

## 直接计数

各信号列展示窗口内报警次数所对应的试验数与该列试验总数，每个试验最多计一次。无变化列为误报。阶跃与斜坡的正负号表示损失增减，周期正负号表示相反起始相位。恢复各列合并全部非零条件，逐条件数据见 groups.csv。

|方法|无变化|阶跃 +1.5|阶跃 −1.5|斜坡 +0.5|斜坡 −0.5|周期 +0.5|周期 −0.5|首次安静/检出|再报警/首次安静|终点安静/检出|右删失|
|---|---|---|---|---|---|---|---|---|---|---|---|
{chr(10).join(ratios)}

{totals["trials"]} 条有扰动的方法记录中，窗口内检出 {totals["detected"]} 条，漏检 {totals["misses"]} 条。检出后有 {totals["first"]} 条曾经连续安静 10 点，其中 {totals["relapsed"]} 条后来再报警。末尾满足安静条件的有 {totals["terminal"]} 条，其余 {totals["right_censored"]} 条按右删失处理。首次安静口径比终点安静多计 {totals["first"] - totals["terminal"]} 条。再报警后仍可能重新满足终点条件。观察期外情况未知。

## 复算口径

- 固定 80 点参考，预热 20 点，检测区间 [20,100)，恢复区间 [100,140)。索引从 0 开始。所有方法、噪声和信号统一使用 40 点随访。恢复时间从扰动结束起算，计入连续 10 点确认期。检出延迟从扰动首点起算，当点报警计 0。
- 正态噪声与 4% 标准差为 4 的混合正态噪声各 {trials} 组。混合分布按理论标准差 √1.6 归一化。相对噪声标准差，阶跃、由零逐渐增加的线性斜坡、两周期正弦信号各设置 ±0.5 和 ±1.5 四种幅度。无变化对照共用同一组噪声。
- 无变化只算误报。扰动窗口内有报警才参与恢复评估。漏检只计漏检，不进入删失分母。首次安静后再次报警计复发。末次报警后至终点连续安静至少 10 点才算终点恢复，确认时间取最终安静段的第 10 点。空白表示无定义，未补零。条件均值只使用已观测样本。
- EWMA、CUSUM、WINDOW 和 BAYES 主要响应损失上升，CHANGE_POINT 比较局部后段是否上移。损失下降和周期振荡不能按相同敏感度解释。KS 与 PSI 使用分布差异。窗口内报警可能延续自预热段，不能证明由干预导致。此处只评价告警轨迹，无生产策略变更或实际平台收益推断。
- 在项目虚拟环境运行 `python -m scripts.drift24_eval <新空目录> --trials {trials}`。traces.csv 包含种子、所有报警索引与逐条判定。groups.csv 按检测器、噪声、形态和幅度分组。summary.json 固定代码、阈值与文件摘要。旧报告使用不同窗口与种子，不能直接与本表作前后效果比较。
"""
    (out / "方法与结果.md").write_text(doc, encoding="utf8")
    print(json.dumps(info, ensure_ascii=False))


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--trials", type=int, default=40)
    args = parser.parse_args()
    run(args.directory, args.trials)
