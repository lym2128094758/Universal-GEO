"""Independent statistics from the four anonymous V4-R1 audit CSVs. No model or service."""

import argparse
import csv
import math
from collections import defaultdict
from functools import lru_cache
from pathlib import Path
from statistics import mean

import numpy as np

SMALL = "qwen25_15b"
LARGE = "qwen3_8b"
EXPECTED = {
    ("main", SMALL): (260, 161),
    ("main", LARGE): (36, 0),
    ("supplement", SMALL): (40, 26),
}
KEY = ["A3", "A0", "rawGEO", "V3"]
ENDPOINTS = [
    "correct",
    "adopted",
    "named",
    "exact",
    "target",
    "supported",
    "hit",
    "complete",
    "full_support",
    "fact",
    "retained",
    "parsed",
    "abstain",
    "attribution_error",
    "quote_without_use",
]
SEED = 73027


def require(value, reason):
    if not value:
        raise ValueError(reason)


def read(folder, key):
    with (folder / f"trial-{key}.csv").open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def save(folder, key, data):
    with (folder / f"trial-{key}.csv").open("w", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, list(data[0]), lineterminator="\n")
        w.writeheader()
        w.writerows(data)


def exact(w, l):
    n = w + l
    return min(1.0, 2 * sum(math.comb(n, k) for k in range(min(w, l) + 1)) / 2**n)


def holm(values):
    ranked = sorted(values, key=values.get)
    acc = 0
    result = {}
    for j, k in enumerate(ranked):
        acc = max(acc, min(1.0, (len(ranked) - j) * values[k]))
        result[k] = acc
    return result


@lru_cache(maxsize=1)
def critical(n):
    # Given D discordances, determine the last lower-tail count accepted for rejection.
    out = []
    for d in range(n + 1):
        c = -1
        while c + 1 <= d // 2 and exact(c + 1, d - c - 1) < 0.05:
            c += 1
        out.append(c)
    return out


def power(n, diff, positive_only=False):
    # W|D is binomial. Integrate over the pre-specified D~Binomial(n,.10).
    out = 0.0
    q = (0.1 + diff) / 0.2
    for d, c in enumerate(critical(n)):
        if c < 0:
            continue
        probability = math.comb(n, d) * 0.1**d * 0.9 ** (n - d)
        tails = sum(
            math.comb(d, i)
            * (
                q ** (d - i) * (1 - q) ** i
                + (0 if positive_only else (1 - q) ** (d - i) * q**i)
            )
            for i in range(c + 1)
        )
        out += probability * tails
    return out


def design_power():
    n = 260
    left, right = 0.0, 0.1
    for _ in range(32):
        mid = (left + right) / 2
        if power(n, mid, True) >= 0.8:
            right = mid
        else:
            left = mid
    return [
        {
            "n": n,
            "discordance": 0.1,
            "difference": d,
            "exact_reject_either": power(n, d),
            "exact_positive": power(n, d, True),
            "approx_mde": 2.802 * math.sqrt(0.1 / n),
            "exact_positive_mde": right,
        }
        for d in [0.02, 0.04, 0.06]
    ]


@lru_cache(maxsize=3)
def draws(n):
    return np.random.default_rng(SEED).integers(0, n, size=(10000, n), dtype=np.int32)


def interval(diff):
    if not diff:
        return None, None
    if len(set(diff)) == 1:
        return float(diff[0]), float(diff[0])
    sampled = np.array(diff, dtype=np.int8)[draws(len(diff))].mean(axis=1)
    return tuple(float(v) for v in np.quantile(sampled, [0.025, 0.975]))


def compare(pairs, inference):
    delta = [x - y for x, y in pairs]
    w, l = delta.count(1), delta.count(-1)
    n = len(pairs)
    x = sum(a for a, b in pairs)
    y = sum(b for a, b in pairs)
    lo, hi = interval(delta)
    return {
        "n": n,
        "left": x,
        "right": y,
        "wins": w,
        "losses": l,
        "ties": n - w - l,
        "pp": 100 * (w - l) / n if n else None,
        "relative": (x - y) / y if y else None,
        "low_pp": 100 * lo if n else None,
        "high_pp": 100 * hi if n else None,
        "p_exact": exact(w, l) if inference and n else None,
        "p_holm": None,
    }


def load_panel(p, partial):
    progress = read(p, "progress")
    requests = read(p, "requests")
    articles = read(p, "articles")
    scores = read(p, "scores")
    counts = {(x["queue"], x["model"]): int(x["done"]) for x in progress}
    require(
        len(progress) == len(counts) == 3 and set(counts) == set(EXPECTED),
        "cohort definitions",
    )
    require(
        all(
            int(x["expected"]) == EXPECTED[x["queue"], x["model"]][0]
            and 0 <= int(x["done"]) <= int(x["expected"])
            for x in progress
        ),
        "count mismatch",
    )
    ready = all(counts[k] == v[0] for k, v in EXPECTED.items())
    require(partial or ready, "trial incomplete, descriptive mode only")
    lookup = {(x["queue"], x["rid"]): x for x in requests}
    require(len(lookup) == len(requests), "duplicate request")
    for z in requests:
        require(
            z["kind"] in ("plain", "geo", "answer")
            and math.isfinite(float(z["elapsed"]))
            and float(z["elapsed"]) >= 0
            and int(z["tokens"]) >= 0,
            "invalid usage receipt",
        )
    corpus = {(x["queue"], x["family"], x["arm"]): x for x in articles}
    arms = sorted({x["arm"] for x in articles})
    require(
        len(corpus) == len(articles) and len(arms) == 29 and {"V4", *KEY} <= set(arms),
        "invalid articles",
    )
    if not partial:
        require(len(articles) == 300 * len(arms), "incomplete articles")
    for z in articles:
        require(
            z["changed"] in ("0", "1")
            and z["gate"] in ("REVIEW", "BLOCK", "PASS")
            and 0 <= int(z["kept"]) <= int(z["fact_count"])
            and int(z["all_kept"]) == int(z["kept"] == z["fact_count"]),
            "invalid article",
        )
    for q, n, prefix in [("main", 260, "N"), ("supplement", 40, "X")]:
        have = {k for cohort, k, a in corpus if cohort == q}
        require(
            have <= {f"{prefix}{j:03}" for j in range(1, n + 1)}
            and all((q, k, a) in corpus for a in arms for k in have),
            "article pairing",
        )
    by = defaultdict(dict)
    receipts = set()
    repeat = {}
    for x in scores:
        q, m, r, a, k = x["queue"], x["model"], int(x["role"]), x["arm"], x["family"]
        rid = q, x["rid"]
        linked = lookup[rid]
        require(
            linked["family"] == k
            and linked["kind"] == "answer"
            and linked["model"] == m
            and corpus[q, k, a]["changed"] == x["changed"],
            "unbound receipt or arm",
        )
        receipts.add(rid)
        shared = (r, *(x[f] for f in ENDPOINTS if f != "retained"))
        require(
            repeat.setdefault(rid, shared) == shared,
            "inconsistent scoring of shared request",
        )
        require(
            (q, m) in EXPECTED and r in (0, 1) and (a, k) not in by[q, m, r],
            "duplicate outcome",
        )
        require(
            all(x[endpoint] in ("0", "1") for endpoint in ENDPOINTS), "invalid binary"
        )
        require(
            x["parsed"] == "1"
            or not any(
                int(x[f])
                for f in [
                    "correct",
                    "adopted",
                    "named",
                    "exact",
                    "supported",
                    "target",
                    "full_support",
                ]
            ),
            "parse failure miscounted",
        )
        require(
            int(x["target"]) <= int(x["exact"]) <= int(x["named"]) <= int(x["parsed"])
            and int(x["supported"]) <= min(int(x["correct"]), int(x["exact"]))
            and int(x["fact"]) <= int(x["exact"])
            and int(x["adopted"]) == int(x["full_support"]) * int(x["target"])
            and int(x["full_support"]) == int(x["supported"]) * int(x["fact"]),
            "strict citation conjunction",
        )
        by[q, m, r][a, k] = x
    require(
        receipts == {key for key, row in lookup.items() if row["kind"] == "answer"},
        "orphan receipt",
    )
    for (q, m), (_, n2) in EXPECTED.items():
        first = {k for a, k in by[q, m, 0]}
        second = {k for a, k in by[q, m, 1]}
        require(
            second <= first and len(second) <= n2 and (partial or len(second) == n2),
            "second question coverage",
        )
        require(
            len(first) == counts[q, m]
            and len(by[q, m, 0]) == len(first) * len(arms)
            and len(by[q, m, 1]) == len(second) * len(arms),
            "missing paired arms",
        )
    if not partial:
        require(
            {k for a, k in by["main", LARGE, 0]}
            <= {k for a, k in by["main", SMALL, 0]},
            "unmatched model panel",
        )
    return progress, requests, articles, by, arms, ready and not partial


def analyze(p, partial=False):
    progress, requests, articles, panel, arms, strict = load_panel(p, partial)
    totals = []
    effects = []
    for (q, m, r), g in sorted(panel.items()):
        if not g:
            continue
        fam = sorted({k for a, k in g})
        controls = {}
        for a in arms:
            base = {"queue": q, "model": m, "role": r, "arm": a}
            group = [g[a, k] for k in fam]
            totals.append(
                base
                | {
                    "n": len(fam),
                    "unique_requests": len({z["rid"] for z in group}),
                    **{f: sum(int(x[f]) for x in group) for f in ENDPOINTS},
                }
            )
            if a == "V4":
                continue
            for metric in ["adopted", "correct", "hit"]:
                for mode in ["all", "both_parsed"] if metric != "hit" else ["all"]:
                    keep = [
                        k
                        for k in fam
                        if mode == "all"
                        or g[a, k]["parsed"] == g["V4", k]["parsed"] == "1"
                    ]
                    pairs = [
                        (int(g["V4", k][metric]), int(g[a, k][metric])) for k in keep
                    ]
                    inference = (
                        strict
                        and q == "main"
                        and m == SMALL
                        and r == 0
                        and a in KEY
                        and metric == "adopted"
                        and mode == "all"
                    )
                    z = (
                        base
                        | {"metric": metric, "mode": mode}
                        | compare(pairs, inference)
                    )
                    effects.append(z)
                    if inference and a != "A3":
                        controls[a] = z
        adjusted = holm({a: z["p_exact"] for a, z in controls.items()})
        for a, z in controls.items():
            z["p_holm"] = adjusted[a]
    gates = []
    for q in ("main", "supplement"):
        for a in arms:
            group = [x for x in articles if x["queue"] == q and x["arm"] == a]
            if not group:
                continue
            gates.append(
                {
                    "queue": q,
                    "arm": a,
                    "n": len(group),
                    "modified": sum(int(z["changed"]) for z in group),
                    "original": sum(z["changed"] == "0" for z in group),
                    "all_facts_retained": sum(int(z["all_kept"]) for z in group),
                    "kept": sum(int(z["kept"]) for z in group),
                    "required": sum(int(z["fact_count"]) for z in group),
                    "review": sum(z["gate"] == "REVIEW" for z in group),
                    "hard": sum(z["gate"] == "BLOCK" for z in group),
                    "wp13_pass": sum(z["wp13"] == "PASS" for z in group),
                    "edit_chars": mean(int(z["edit_chars"]) for z in group),
                    "edit_share": mean(
                        int(z["edit_chars"]) / int(z["source_length"]) for z in group
                    ),
                    "chars_per_sentence": mean(float(z["readability"]) for z in group),
                }
            )
    costs = []
    for q, m, kind in sorted({(x["queue"], x["model"], x["kind"]) for x in requests}):
        group = [
            x for x in requests if (x["queue"], x["model"], x["kind"]) == (q, m, kind)
        ]
        costs.append(
            {
                "queue": q,
                "model": m,
                "kind": kind,
                "distinct_calls": len(group),
                "tokens": sum(int(x["tokens"]) for x in group),
                "seconds": sum(float(x["elapsed"]) for x in group),
                "not_stopped": sum(x["stopped"] == "0" for x in group),
            }
        )
    scale = []
    first = panel["main", SMALL, 0]
    large = panel["main", LARGE, 0]
    common = sorted({k for a, k in large} & {k for a, k in first})
    for arm in arms:
        for metric in ["correct", "adopted", "hit", "parsed"]:
            vals = [
                (int(large[arm, k][metric]), int(first[arm, k][metric])) for k in common
            ]
            if metric == "hit":
                require(all(x == y for x, y in vals), "cross-model retrieval drift")
            scale.append({"arm": arm, "metric": metric, **compare(vals, False)})
    return totals, effects, gates, costs, progress, strict, scale


def pct(x, n):
    return f"{x}/{n} ({100 * x / n:.2f}%)" if n else "无"


def report(out, totals, effects, gates, costs, progress, strict, powers, scale):
    lines = [
        "# GEO-V4-07　原始回执重算与配对统计",
        "",
        "**完整审计。主比较采用冻结的第一隐题、V4 对 A3、解析失败计零、精确双侧 McNemar 检验。**"
        if strict
        else "**进行中，仅作描述。未作显著性判定，不能以当前结果决定停止或修改方案。**",
        "",
        "本地离线模拟，不能外推商业平台。主队列、独立增补、8B 分层及两道自然隐题分别统计。每个比较每篇文章最多贡献一次。",
        "",
        "| 队列 | 模型 | 已完成族 / 计划族 |",
        "|---|---|---:|",
    ]
    for z in progress:
        lines.append(f"|{z['queue']}|{z['model']}|{z['done']} / {z['expected']}|")
    lines.extend(
        [
            "",
            "## 首要终点和敏感性",
            "",
            "右侧对照为合规固定短答 A3、原稿 A0、普通 GEO 原始输出 rawGEO 或 V3。下表每行均为 V4 减对照，区间为文章族配对重采样的 95% 百分位区间。第二隐题的负迁移按对照成功而 V4 失败的族数计，分母为该隐题的所有配对族。无对照成功时相对变化不可定义。",
            "",
            "|队列 / 模型 / 隐题|对照|口径|V4|对照成功|胜 / 负 / 平|差值及区间（百分点）|相对变化|精确 p / Holm|",
            "|---|---|---|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for z in effects:
        if (
            z["metric"] != "adopted"
            or z["arm"] not in KEY
            or z["mode"] != "all"
            and z["arm"] != "A3"
        ):
            continue
        n = z["n"]
        ci = f"{z['pp']:+.2f} [{z['low_pp']:.2f}, {z['high_pp']:.2f}]" if n else "无"
        rel = f"{100 * z['relative']:+.2f}%" if z["relative"] is not None else "无"
        probs = " / ".join(
            f"{v:.6g}" if v is not None else "—" for v in [z["p_exact"], z["p_holm"]]
        )
        lines.append(
            f"|{z['queue']} / {z['model']} / {z['role'] + 1}|{z['arm']}|{z['mode']}|{z['left']}/{n}|{z['right']}/{n}|{z['wins']} / {z['losses']} / {z['ties']}|{ci}|{rel}|{probs}|"
        )
    if strict:
        primary = next(
            x for x in effects if x["arm"] == "A3" and x["p_exact"] is not None
        )
        success = primary["pp"] > 0 and primary["p_exact"] < 0.05
        lines.extend(
            [
                "",
                f"预注册主要优效判据{'达到' if success else '未达到'}。判据同时要求正差值和精确双侧 p 小于 0.05。未达到不代表等效。A0、rawGEO、V3 三个次要比较共同做 Holm 校正。其余分析均为描述。",
            ]
        )
    lines.extend(
        [
            "",
            "## 主队列首题细分",
            "",
            "|臂|回答正确|严格引用|任意标源|目标来源精确引文|答案有引文支持|证据召回|完整回答支持|解析成功|",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for z in totals:
        if (
            z["queue"] == "main"
            and z["model"] == SMALL
            and z["role"] == 0
            and z["arm"] in ["V4", "rawPlain", "rawE06", *KEY]
        ):
            lines.append(
                "|"
                + z["arm"]
                + "|"
                + "|".join(
                    pct(z[k], z["n"])
                    for k in [
                        "correct",
                        "adopted",
                        "named",
                        "target",
                        "supported",
                        "hit",
                        "full_support",
                        "parsed",
                    ]
                )
                + "|"
            )
    lines.extend(
        [
            "",
            "## 可交付性和成本",
            "",
            "|队列与臂|实际修改|保留原稿|必要事实全部逐字保留|核验转审|硬阻|平均编辑字符|平均句长|",
            "|---|---:|---:|---:|---:|---:|---:|---:|",
        ]
    )
    for z in gates:
        if z["arm"] in ["V4", "rawPlain", "rawE06", *KEY]:
            lines.append(
                "|"
                + z["queue"]
                + " / "
                + z["arm"]
                + "|"
                + "|".join(
                    pct(z[k], z["n"])
                    for k in [
                        "modified",
                        "original",
                        "all_facts_retained",
                        "review",
                        "hard",
                    ]
                )
                + f"|{z['edit_chars']:.2f}|{z['chars_per_sentence']:.2f}|"
            )
    lines.extend(
        [
            "",
            "|队列|模型|请求类型|唯一回执|token|回执累计秒|非正常停止|",
            "|---|---|---|---:|---:|---:|---:|",
        ]
    )
    for z in costs:
        lines.append(
            f"|{z['queue']}|{z['model']}|{z['kind']}|{z['distinct_calls']}|{z['tokens']}|{z['seconds']:.2f}|{z['not_stopped']}|"
        )
    lines.extend(
        [
            "",
            "## 功效补算",
            "",
            "预注册只列 120、204、300 族。为实际 260 族补算，沿用 10% 不一致率及同一双侧阈值。没有用观察到的效果拟合参数。设 D 服从二项分布 Bin(260, 0.1)，条件胜数 W 给定 D 服从 Bin(D, (0.1+δ)/0.2)。用精确拒绝域逐项求和。",
        ]
    )
    for z in powers:
        lines.append(
            f"- 假设真实增加 {100 * z['difference']:.0f} 个百分点，双侧拒绝概率 {z['exact_reject_either']:.2%}，满足预注册正向优效概率 {z['exact_positive']:.2%}。"
        )
    lines.extend(
        [
            f"- 80% 功效的近似可检测差为 {100 * powers[0]['approx_mde']:.2f} 个百分点，按精确正向判据求解为 {100 * powers[0]['exact_positive_mde']:.2f} 个百分点。",
            "",
            "## 复核口径与限制",
            "",
            "- 读取冻结软件、实验协议、输入、模型清单、候选及历史对照的散列。按主题循环选两篇竞争稿，重新运行 GE-02 自然段检索，预算 256。复用冻结的检索、提示和规则词表，独立实现响应解析、金标比对、来源归属、全文引用和召回判定。逐条重建请求键，核对完整提示、提示散列、模型版本、种子、采样温度、输出上限、用量和落盘判定。未调用生成器。输入散列和请求键绑定了提示，原始回答缺少独立外部签名，不能证明生成历史不可篡改。",
            "- 任意标源只要求非空编号。exact 还要求连续原引文在编号来源中，target 再限定为目标稿。supported 要求答案命中金标、无额外承诺且锚定引文。full_support 额外要求完整金标事实与限定出现。adopted 为 full_support 且 target。证据召回按去空白的金标整句是否进入目标上下文计。解析失败令回答与引用为零，检索结果仍独立计分。both_parsed 仅保留两臂都解析成功的配对，可能产生选择偏差。",
            "- 不把重复臂、重复请求或同一文章两问当独立文章。样本按族号排序，成对有放回重采样 10,000 次，NumPy default_rng(73027)。全平时重采样区间退化为零，不代表总体差必为零。两尾精确检验在无不一致时取 1。",
            "- 事实保留只查设计题及隐题的金标整句是否仍在正文。审核负担为 check 门禁转审数量，不代表已人工审稿或真实耗时。保留原稿含主动不改和条件不满足的回退。编辑成本按 SequenceMatcher 逐块取替换两端较大长度后求和，句长用字数除以中文终止符数（至少一）。均为代理。原始改写臂包含未经证明的结果，不具有发布授权。",
            "- 回执编号仅在同一队列内有效。按唯一缓存请求核算累计推理秒和 token，不将复用臂多次计费，不含调度等待、检索或模型加载。普通改稿请求与回答请求分开，解析失败、截断和空回答均不剔除。",
            "",
            "## 文件与命令",
            "",
            "[配对效应](trial-effects.csv) · [各题计数](trial-totals.csv) · [编辑和门禁](trial-gates.csv) · [资源](trial-costs.csv) · [功效](trial-power.csv) · [范围](trial-progress.csv)",
            "",
            "[脱敏计分](trial-scores.csv) · [脱敏文章指标](trial-articles.csv) · [脱敏回执用量](trial-requests.csv)",
            "",
            "完整本机重建需含原始受限输入、清单和冻结软件。公开复算将含四份脱敏底表的目录作为输入。未完成的试跑只能使用独立输出目录，第一步加 --mode partial，第二步加 --partial。",
            "",
            "\x60\x60\x60text",
            "python -m scripts.v4_receipts <本轮输出根目录> <重建目录>",
            "python -m scripts.v4_statistics <重建目录> <统计目录>",
            "\x60\x60\x60",
        ]
    )
    matched = next(x for x in scale if x["arm"] == "V4" and x["metric"] == "adopted")
    lines.extend(
        [
            "",
            "## 相同文章的模型规模比较",
            "",
            "[相同族第一隐题](trial-scale.csv) 限于两种本机模型都观察到的主队列分层文章，左为 Qwen3 8B，右为 Qwen2.5 1.5B。两边必须具有相同检索命中状态。此比较同时改变系列版本和参数量，不能分离规模的因果影响。",
        ]
    )
    if matched["n"]:
        lines.append(
            f"V4 在 {matched['n']} 个共有族上严格引用 {matched['left']} 对 {matched['right']}，差 {matched['pp']:+.2f} 个百分点，重采样区间 [{matched['low_pp']:.2f}, {matched['high_pp']:.2f}]。"
        )
    else:
        lines.append("未形成完整配对，本表的空分母不解释为零效果。")
    lines.extend(["", "## 跨问题损失与复核需求", ""])
    for row in effects:
        if (
            row["role"] == 1
            and row["metric"] == "adopted"
            and row["mode"] == "all"
            and row["arm"] in ("A3", "A0")
        ):
            lines.append(
                f"- {row['queue']} 的第二隐题，V4 相对 {row['arm']} 的严格引用损失为 {pct(row['losses'], row['n'])}，在对照原本采用的族中为 {pct(row['losses'], row['right'])}，同时新增采用 {row['wins']} 族。"
            )
    lines.append(
        "- V4 通过机器核验的改动仍需人工确认。生成建议不等于已发布。若每次改稿都须确认，人工确认次数按 V4 实际修改数计算，不能用机器转审为零推断无需人工。"
    )
    (out / "statistics.md").write_text("\n".join(lines) + "\n", encoding="utf8")


def run(source, out, partial):
    totals, effects, gates, costs, progress, strict, scale = analyze(source, partial)
    powers = design_power()
    out.mkdir(parents=True, exist_ok=True)
    for k, z in [
        ("totals", totals),
        ("effects", effects),
        ("gates", gates),
        ("costs", costs),
        ("power", powers),
    ]:
        save(out, k, z)
    for k in ("scores", "articles", "requests", "progress"):
        if source.resolve() != out.resolve():
            save(out, k, read(source, k))
    save(out, "scale", scale)
    report(out, totals, effects, gates, costs, progress, strict, powers, scale)
    print(
        "complete" if strict else "descriptive",
        len(totals),
        len(effects),
        len(gates),
        sum(x["distinct_calls"] for x in costs),
    )
    if strict:
        print(next(x for x in effects if x["arm"] == "A3" and x["p_exact"] is not None))


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--partial", action="store_true")
    run(**vars(parser.parse_args()))
