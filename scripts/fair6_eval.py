"""Run BUILD-006 in one process; no external or historical model calls."""

import csv
import json
import platform
import random
import sys
from collections import defaultdict
from hashlib import sha256
from pathlib import Path
from statistics import fmean

from geo.build_planning.benchmark import scenario
from geo.build_planning.fair6 import (
    POLICIES,
    independent_replay,
    independent_truth,
    solve,
)
from geo.build_planning.search import EXACT


def case(n, seed, chain):
    r = random.Random(60000 + seed)
    p = scenario(n, seed % 3 + 1, chain, False, seed)
    p["queries"] = ["coverage", "precision"]
    p["blocks"] = [f"sec{i // 4}/b{i}" for i in range(n)]
    q = {}
    sigma = {}
    for i, a in enumerate(p["actions"]):
        a["blocks"] = [p["blocks"][i]]
        a["strategy"] = f"group{i // 3}"
        x = r.randint(-3, 5)
        q[a["id"]] = {"precision": x, "coverage": a["gain"] - x}
        sigma[a["id"]] = r.randrange(0, 5)
    # Removing an externally referenced target is permitted only after unlinking.
    p["actions"][-2]["removes"] = [p["blocks"][0]]
    p["actions"][-3]["removes"] = [p["blocks"][-1]]
    if seed % 2 == 0:
        p["failures"] = ["a0"]
        p["spent"] = 1
    return {
        "as_of": 20,
        "problem": p,
        "estimated_at": {a["id"]: 19 for a in p["actions"]},
        "interaction_estimated_at": 19,
        "references": {p["blocks"][-1]: [p["blocks"][0]]},
        "query_deltas": q,
        "uncertainty": sigma,
    }


def dump(root, name, rows):
    with (root / name).open("w", encoding="utf-8-sig", newline="") as fp:
        writer = csv.DictWriter(fp, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def canonical(obj):
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))


def emit(root):
    root.mkdir(parents=True, exist_ok=True)
    observations = []
    inputs = []
    cross = []
    bounds = []
    for n in (6, 12, 32, 64, 128):
        for seed in (93211, 93212, 93213):
            for chain in ("short", "long"):
                f = case(n, seed, chain)
                uid = sha256(canonical(f).encode()).hexdigest()
                meta = {"id": uid, "n": n, "seed": seed, "chain": chain}
                inputs.append({**meta, "forecast": f})
                oracle = None
                if n == 6:
                    truth = independent_truth(f)
                    oracle = truth["gain"]
                    for name in sorted(EXACT):
                        record = solve(f, name, limit=500000, seed=seed)
                        if not record["proven"] or record["gain"] != oracle:
                            raise RuntimeError(("exact disagreement", uid, name))
                        cross.append(
                            {
                                **meta,
                                "policy": name,
                                "truth": oracle,
                                "gain": record["gain"],
                                "attempts": record["attempts"],
                                "prefixes": truth["examined"],
                                "feasible": truth["feasible_prefixes"],
                                "truth_path": " ".join(truth["operations"]),
                                "path": " ".join(record["operations"]),
                            }
                        )
                for mode, limit in (("attempts", 480), ("wall_ms", 30)):
                    names = [
                        k for k in POLICIES if k != "STATIC_CP_SAT" or mode == "wall_ms"
                    ]
                    random.Random(seed + n + len(chain)).shuffle(names)
                    runs = [
                        solve(f, k, mode=mode, limit=limit, seed=seed) for k in names
                    ]
                    # Hidden *synthetic* outcome perturbations are produced only
                    # after all policies have committed paths for this arm.
                    r = random.Random(980000 + seed + n)
                    noise = {
                        k: r.randint(-v, v) for k, v in sorted(f["uncertainty"].items())
                    }
                    lower = max(row["gain"] for row in runs)
                    upper = min(row["upper"] for row in runs)
                    if lower > upper or (
                        oracle is not None and not lower <= oracle <= upper
                    ):
                        raise RuntimeError(
                            ("invalid bounds", uid, lower, upper, oracle)
                        )
                    bounds.append(
                        {
                            **meta,
                            "mode": mode,
                            "limit": limit,
                            "lower": lower,
                            "upper": upper,
                            "gap": upper - lower,
                            "independent_truth": oracle,
                        }
                    )
                    for row in runs:
                        path = row["operations"]
                        checked = independent_replay(f, path)
                        if checked is None or checked["gain"] != row["gain"]:
                            raise RuntimeError("independent replay failed")
                        if (
                            mode == "attempts"
                            and max(row["attempts"], row["visits"]) > limit
                        ):
                            raise RuntimeError("attempt overrun")
                        if (
                            abs(sum(row["strategy_credit"].values()) - row["gain"])
                            > 1e-6
                        ):
                            raise RuntimeError("allocation does not reconcile")
                        observations.append(
                            {
                                **meta,
                                **{
                                    k: v
                                    for k, v in row.items()
                                    if k
                                    not in (
                                        "alternatives",
                                        "operations",
                                        "query",
                                        "strategy_credit",
                                    )
                                },
                                "query": canonical(row["query"]),
                                "credit": canonical(row["strategy_credit"]),
                                "frontier": len(row["alternatives"]),
                                "path": " ".join(path),
                                "synthetic_after_dispatch": row["gain"]
                                + sum(noise[k] for k in path),
                                "regret_to_best_feasible": lower - row["gain"],
                                "truth": oracle,
                                "regret_to_truth": None
                                if oracle is None
                                else oracle - row["gain"],
                            }
                        )
    (root / "forecasts.jsonl").write_text(
        "".join(canonical(x) + "\n" for x in inputs), encoding="utf8"
    )
    dump(root, "runs.csv", observations)
    dump(root, "bounds.csv", bounds)
    dump(root, "independent.csv", cross)
    groups = defaultdict(list)
    for row in observations:
        groups[row["mode"], row["algorithm"]].append(row)
    aggregate = []
    for (mode, name), rows in sorted(groups.items()):
        aggregate.append(
            {
                "mode": mode,
                "algorithm": name,
                "n_cases": len(rows),
                "mean_gain": fmean(x["gain"] for x in rows),
                "mean_synthetic_after": fmean(
                    x["synthetic_after_dispatch"] for x in rows
                ),
                "mean_regret_to_best_feasible": fmean(
                    x["regret_to_best_feasible"] for x in rows
                ),
                "mean_search_ms": fmean(x["search_ms"] for x in rows),
                "max_overrun_ms": max(x["overrun_ms"] for x in rows)
                if mode == "wall_ms"
                else None,
                "exhausted_proofs": sum(x["proven"] for x in rows),
            }
        )
    dump(root, "summary.csv", aggregate)
    wall = [r["overrun_ms"] for r in observations if r["mode"] == "wall_ms"]
    scaled = {}
    for n in (6, 12, 32, 64, 128):
        scaled[n] = {}
        for mode in ("attempts", "wall_ms"):
            group = [x for x in bounds if x["n"] == n and x["mode"] == mode]
            scaled[n][mode] = round(fmean(x["gap"] for x in group), 2)
    scale_table = "\n".join(
        f"|{n}|{d['attempts']}|{d['wall_ms']}|" for n, d in scaled.items()
    )
    limits = (
        f"Python {platform.python_version()} · {platform.system()} {platform.machine()} · "
        f"{len(observations)} 路径，{len(cross)} 组小实例交叉复核。"
    )
    report = f"""# BUILD-006 离线规划复核

{limits}

30 份冻结合成输入，5 种规模、3 个新种子、2 种前置链。每臂随机化执行次序，固定种子。所有输出逐路径通过独立重算。小规模穷举独立于现有 World 和 Search，6 份输入分别与四种完成搜索的精确算法交叉核对，分数全部相符。较大实例不声称已知真值。详见 independent.csv、bounds.csv、runs.csv、summary.csv 与 forecasts.jsonl。

## 可行值与上界之间的平均差额

|动作数|480 次尝试|30 毫秒|
|---:|---:|---:|
{scale_table}

同一实例的下界取独立回放通过的最高预测分，上界取各算法有效界最小值。差额为预测分单位。各试验臂内单独计算，不能直接当作不同预算下的算法差距。较大实例 regret_to_truth 保留空白。regret_to_best_feasible 只相对于当次已找到的最佳前缀。

## 公平性和可见信息

- 480 次尝试组对拒绝和成功的 advance 都计费，重新应用、模拟也计入。附加 480 次访问上限，防止 MCTS 在终端反复访问而不消耗转移次数。此预算不等于等 CPU。CP-SAT 内部冲突无法等价为一次文章转移，因此只在墙钟组参测。NO_OP 不必耗尽预算。
- 30 毫秒组从调度前开始计时，包括选择器、构图和模型求解。独立重算和报告另计。截止采用协作式检查，{sum(v > 0 for v in wall)}/{len(wall)} 次超过名义截止，最大超出 {max(wall):.3f} 毫秒，原始数据保留。CP-SAT 单线程仅对起点可行子集求解，再动态复核，原生最优不代表动态全局最优。
- 仅允许截至调度时的估计与已知故障。未来撤权、未来时间戳和未登记字段被拒绝。synthetic_after_dispatch 的随机扰动在所有路径确定后生成，规划器只见事先给出的预测及误差半径。输入时间戳由调用端声明，真实日志仍需可信来源校验。此次未调用模型，未采集平台数据，未改写文章。
- PARETO 保留已访问路径中查询、总分、成本和风险的非支配解，未访问的解无法保证。查询分量按动作累加，协同另列。RISK_SENSITIVE 以预测分减误差半径之和排序，评测同时保留未惩罚分。HIERARCHICAL 按文章块路径的章节前缀保留分支，属于启发式。组合信用将一次触发的相互作用均摊给新增成员，不能解释因果效果。

## 正确性、复杂度与反例

独立验证器从原始快照和已授权检查点开始，逐步重新检查前提、预算、互斥、授权、版本、块与引用，末尾根据集合差重新结算一次交互项。每个合法前缀都可终止，穷举保留空路径。若有 A 种动作、H 步，最多检查 1+A+…+A^H 个前缀，每条路径按历史、约束和协同条目重新扫描。超过上限会报错。深度优先的待展开栈至多 O(AH) 个路径，各路径占 O(H) 空间。记忆化按相同未来状态合并，未用动作次数、剩余资源、授权和版本均属状态。上界去掉所有成本、前提、冲突及引用约束，取可用次数内最多 H 个正增益，再加全部未触发的正协同，故不会低于任意可行分，但可能很松。遇到负交互或重复使用，不能把历史已获得的协同再次计入。

反例见 tests/unit/test_fair6.py。先投入 −2 再执行两次 +5 并触发一次 +8 协同，合计 16。贪心先选互斥的 +4，静态子集无法解锁后续动作。另有删除引用目标后再恢复的非法中间态、已撤权检查点、同一模型未来估计、彼此冲突的查询和不消耗新转移的终端重复访问测试。未据此作出算法创新或真实收益结论。

在工程目录运行 \\`.venv\\Scripts\\python.exe scripts\\fair6_eval.py D:\\gpt\\outputs\\GEO-SYSTEM-BUILD-006\\`。更换输出目录即可独立复算。墙钟结果随本机负载变化。
"""
    (root / "公平评测.md").write_text(report, encoding="utf8")
    print(limits, scaled, round(max(wall), 3))


if __name__ == "__main__":
    emit(Path(sys.argv[1]))
