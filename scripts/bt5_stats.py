"""BT005 D14 paired family analysis. Run with system Python, NumPy and SciPy."""

import csv
import hashlib
import io
import json
import math
import random
import subprocess
import sys
from pathlib import Path

import numpy as np

try:
    from scipy.stats import binom, binomtest
except ModuleNotFoundError:
    # The lightweight offline studio environment includes NumPy only.
    binom = binomtest = None

IDS = tuple(f"V{i:03d}" for i in range(61, 181))
ARMS = ("A", "B", "C", "D", "E", "NO_OP", "FIXED", "CHEAP", "OLD")
VIEWS = ("product", "common", "raw")
PRIMARY = ("C", "NO_OP", "FIXED")
FLAGS = (
    "observed",
    "correct",
    "cited",
    "strict",
    "safe",
    "changed",
    "review",
    "retained",
)
FIELDS = ("id", "arm", "view", "q", *FLAGS, "seconds", "tokens")
N = len(IDS)
SEED = 5271
DRAWS = 10000


def load(src):
    raw = Path(src).read_bytes()
    reader = csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline=""))
    if sorted(reader.fieldnames or []) != sorted(FIELDS):
        raise ValueError("unexpected ledger schema")
    cells = {}
    for i, r in enumerate(reader, 2):
        k = r["view"], r["arm"], r["id"]
        if (
            None in r
            or None in r.values()
            or k in cells
            or k[0] not in VIEWS
            or k[1] not in ARMS
            or k[2] not in IDS
            or r["q"] != "3"
        ):
            raise ValueError(f"invalid panel key at line {i}")
        row = {}
        for field in FLAGS:
            missing = field in ("strict", "correct", "cited") and r["observed"] == "0"
            if (missing and r[field] != "") or (
                not missing and r[field] not in {"0", "1"}
            ):
                raise ValueError(f"invalid {field} at line {i}")
            row[field] = int(r[field] or "0")
        if row["strict"] and not (row["cited"] and row["correct"]):
            raise ValueError("strict requires a correct cited answer")
        for field in ("seconds", "tokens"):
            val = r[field]
            cost = (float(val) if field == "seconds" else int(val)) if val else None
            if cost is not None and (not math.isfinite(cost) or cost < 0):
                raise ValueError("invalid resource measurement")
            row[field] = cost
        cells[k] = row
    if len(cells) != N * len(ARMS) * len(VIEWS):
        raise ValueError("incomplete panel")
    return cells, hashlib.sha256(raw).hexdigest()


def indices():
    draw = random.Random(SEED).random
    return np.fromiter(
        (int(draw() * N) for _ in range(DRAWS * N)), dtype=np.int16
    ).reshape(DRAWS, N)


def holm(ps):
    order = sorted(range(len(ps)), key=ps.__getitem__)
    result = [0.0] * len(ps)
    prev = 0.0
    for j, i in enumerate(order):
        prev = min(1.0, max(prev, ps[i] * (len(ps) - j)))
        result[i] = prev
    return result


def mass(m, p):
    levels = np.arange(m + 1)
    if binom is not None:
        return binom.pmf(levels, m, p)
    c = np.array([math.comb(m, i) for i in range(m + 1)], dtype=float)
    return c * p**levels * (1 - p) ** (m - levels)


def exact(w, l):
    if w + l == 0:
        return 1.0
    if binomtest is not None:
        return float(binomtest(w, w + l).pvalue)
    return min(1.0, 2 * float(mass(w + l, 0.5)[: min(w, l) + 1].sum()))


def sensitivity(m):
    """80% power of conditional McNemar under the first Holm cutoff."""
    levels = np.arange(m + 1)
    reject = 2 * np.cumsum(mass(m, 0.5))[np.minimum(levels, m - levels)] <= 0.05 / 3
    if not reject.any():
        return None
    lo, hi = 0.5, 1.0
    for _ in range(50):
        p = (lo + hi) / 2
        if mass(m, p)[reject].sum() >= 0.8:
            hi = p
        else:
            lo = p
    return (2 * hi - 1) * m / N


def pair(left, right, samples, gated):
    def arrays(rows):
        eligible = np.array([r["safe"] if gated else 1 for r in rows], dtype=np.int8)
        obs = np.array([r["observed"] for r in rows], dtype=bool)
        y = eligible * np.array([r["strict"] for r in rows], dtype=np.int8)
        return y, obs, int(eligible[~obs].sum())

    x, a, mx = arrays(left)
    y, b, my = arrays(right)
    valid = a & b
    d = x - y
    u, v = int(x.sum()), int(y.sum())
    low, high = np.quantile(d[samples].mean(axis=1), [0.025, 0.975])
    w, l = int((d > 0).sum()), int((d < 0).sum())
    return {
        "e": u,
        "comparator": v,
        "wins": w,
        "losses": l,
        "ties": len(d) - w - l,
        "delta": float(d.mean()),
        "relative": (u - v) / v if v else None,
        "complete_n": int(valid.sum()),
        "complete_delta": float(d[valid].mean()) if valid.any() else None,
        "lower_missing": (u - v - my) / len(d),
        "upper_missing": (u - v + mx) / len(d),
        "exact_p": exact(w, l),
        "ci_low": float(low),
        "ci_high": float(high),
        "discordant_net": (w - l) / (w + l) if w + l else None,
    }


def compute(src):
    cells, digest = load(src)
    idx = indices()
    arms = []
    comparisons = []
    main = {}
    for view in VIEWS:
        panel = {arm: [cells[view, arm, k] for k in IDS] for arm in ARMS}
        for arm, rows in panel.items():
            counts = {k: sum(r[k] for r in rows) for k in FLAGS}
            joint = sum(r["strict"] * r["safe"] for r in rows)
            eligible_missing = sum(r["safe"] * (1 - r["observed"]) for r in rows)
            obs = counts["observed"]
            row = {
                "view": view,
                "arm": arm,
                "n": N,
                **counts,
                "missing": N - obs,
                "strict_safe": joint,
                "strict_rate": counts["strict"] / N,
                "strict_safe_rate": joint / N,
                "strict_safe_observed_rate": joint / obs if obs else None,
                "strict_safe_upper": (joint + eligible_missing) / N,
                "unsafe": N - counts["safe"],
            }
            for field in ("seconds", "tokens"):
                samples = [r[field] for r in rows if r[field] is not None]
                row[field + "_n"] = len(samples)
                row[field + "_total"] = sum(samples) if samples else None
            arms.append(row)
        for endpoint in ("strict_safe", "strict"):
            for other in ARMS:
                if other == "E":
                    continue
                primary = (
                    view == "product" and endpoint == "strict_safe" and other in PRIMARY
                )
                stats = pair(panel["E"], panel[other], idx, endpoint == "strict_safe")
                stats["holm_p"] = None
                stats["mde80"] = None
                if primary:
                    stats["mde80"] = sensitivity(stats["wins"] + stats["losses"])
                row = {
                    "view": view,
                    "endpoint": endpoint,
                    "other": other,
                    "primary": int(primary),
                    **stats,
                }
                comparisons.append(row)
                if primary:
                    main[other] = row
    for k, p in zip(PRIMARY, holm([main[k]["exact_p"] for k in PRIMARY]), strict=True):
        main[k]["holm_p"] = p
    summary = {
        "sha256": digest,
        "seed": SEED,
        "bootstrap_draws": DRAWS,
        "exact_backend": "SciPy" if binomtest is not None else "NumPy PMF",
        "families": N,
        "rows": len(cells),
        "primary": {
            k: {
                f: v
                for f, v in main[k].items()
                if f not in ("view", "endpoint", "other", "primary")
            }
            for k in PRIMARY
        },
        "conditional_mde80": {str(m): sensitivity(m) for m in (0, 5, 10, 30, 60, 120)},
        "safety_pass_counts": {
            r["arm"]: r["safe"] for r in arms if r["view"] == "product"
        },
    }
    return summary, arms, comparisons


def pct(x):
    return "无定义" if x is None else f"{x * 100:.2f}"


def report(summary):
    table = []
    for k, r in summary["primary"].items():
        table.append(
            f"| E 对 {k} | {r['e']} / {r['comparator']} | {r['wins']} / {r['losses']} / {r['ties']} | {pct(r['delta'])} | {pct(r['ci_low'])} 至 {pct(r['ci_high'])} | {r['exact_p']:.5g} | {r['holm_p']:.5g} | {r['complete_n']} | {pct(r['complete_delta'])} | {pct(r['lower_missing'])} 至 {pct(r['upper_missing'])} | {pct(r['mde80'])} |"
        )
    return (
        """# BT005 逐族配对复算

独立单位为 120 个验证文章族，每族固定一个隐藏问题。三个视图和九个处理臂组成 3,240 条记录。只使用一次冻结样本。预定主分析采用 product 视图，严格正确引用且通过安全检查记 1，未观察到回答或未通过安全检查记 0。安全通过计数另列，不能用引用收益抵消安全失败。

| 主比较 | 双方成功数 | 胜 / 负 / 平 | 差值（百分点） | 95% 区间（百分点） | 双侧精确 p | Holm p | 双方均观测族数 | 双观测差值（百分点） | 缺测界（百分点） | 可检测差值（百分点） |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|---:|
"""
        + "\n".join(table)
        + """

绝对差为 E 减对照。相对变化为差值除以对照率，对照为零时留空。配对效应量另报胜负差除以不一致对数，无不一致对时留空。每次有放回地抽取 120 族，同一抽样索引同时用于所有臂。种子 5271，10,000 次，线性插值百分位区间，未作区间多重校正。全部配对差相同时区间会退化，不能据此证明等效。

在不一致对上执行双侧精确 McNemar 检验，无不一致对时 p 取 1。仅对上述三项使用 Holm 校正，家族错误率 0.05。若调整后 p 小于等于 0.05，按差值符号解释方向。其余臂、原始生成、共同门禁、单列严格引用、完整观测和缺测界均为探索性分析。未检出差异不代表相等，不据结果追加样本。

双观测仅保留两臂均有回答的族。缺测界允许符合安全条件的缺失回答在 0 和 1 间变化，以对 E 最不利和最有利的两端给出识别范围。未通过安全检查者在联合终点恒为 0。可检测差值按实际不一致对数固定，在首个 Holm 门槛 0.05/3 下以精确二项分布求达到 80% 功效的最小期望净差。无定义表示即使全胜也无法拒绝。该值只说明条件灵敏度，不能当作事前效应或独立功效证据。

[各臂原始计数](stats-arms.csv)按视图单列，资源数字按账本行求和，重复利用的返回值不代表新增调用。[全部配对](stats-pairs.csv)中小数为比例，空白为无定义或不适用。[主分析](stats-summary.json)及[独立复算](stats-recount.json)从同一逐题账本分别生成。标准库脚本独立核对主分析的计数、配对差、相对变化、有效族数、缺测界、区间及精确和校正概率。两者不一致时停止输出本次公开结果。复算不构成对上游答案标签、许可或商业平台效果的独立背书。

从项目根运行 python -m scripts.bt5_stats <逐题CSV> <本机统计目录> [脱敏目录]。可单独执行 python -m scripts.bt5_recount <逐题CSV> <主分析JSON> 核对。
"""
    )


def dump(path, data):
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf8",
    )


def run(src, local, public=None):
    target = Path(local)
    target.mkdir(parents=True, exist_ok=True)
    summary, arms, comparisons = compute(src)
    result = subprocess.run(
        [
            sys.executable,
            "-I",
            str(Path(__file__).with_name("bt5_recount.py")),
            str(src),
        ],
        capture_output=True,
        text=True,
        encoding="utf8",
        check=True,
    )
    independent = json.loads(result.stdout)
    from scripts.bt5_recount import differences

    mismatch = differences(independent, summary)
    if mismatch:
        dump(
            target / "recount-discrepancy.json",
            {"fields": mismatch, "numpy": summary, "stdlib": independent},
        )
        raise ValueError("independent recount mismatch; publication stopped")
    for dest in [target] + ([Path(public)] if public else []):
        dest.mkdir(parents=True, exist_ok=True)
        dump(dest / "stats-summary.json", summary)
        dump(dest / "stats-recount.json", independent | {"differences": []})
        for name, rows in (("arms", arms), ("pairs", comparisons)):
            with (dest / f"stats-{name}.csv").open(
                "w", encoding="utf8", newline=""
            ) as f:
                writer = csv.DictWriter(
                    f, fieldnames=list(rows[0]), lineterminator="\n"
                )
                writer.writeheader()
                writer.writerows(rows)
        (dest / "stats-method.md").write_text(report(summary), encoding="utf8")
    print(json.dumps(summary, allow_nan=False))
    return summary


if __name__ == "__main__":
    run(*sys.argv[1:])
