"""Exploratory paired effect checks. Public inputs only, deterministic, standard library."""

import csv
import itertools
import math
import random
import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean
from xml.sax.saxutils import escape


def read(p):
    with p.open(newline="", encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def write(p, data):
    with p.open("w", newline="", encoding="utf8") as f:
        fp = csv.DictWriter(f, fieldnames=list(data[0]), lineterminator="\n")
        fp.writeheader()
        fp.writerows(data)


def paired(direction, comparison, unit, endpoint, pairs):
    d = [a - b for a, b in pairs]
    assert d and all(math.isfinite(v) for v in d)
    z = [v for v in d if v]
    expected = abs(sum(d))
    exact = sum(
        abs(sum(a * b for a, b in zip(signs, z, strict=True))) >= expected - 1e-10
        for signs in itertools.product([-1, 1], repeat=len(z))
    ) / (2 ** len(z))
    g = random.Random(41573)
    boot = sorted(sum(g.choices(d, k=len(d))) / len(d) for _ in range(10000))
    return {
        "direction": direction,
        "contrast": comparison,
        "unit": unit,
        "endpoint": endpoint,
        "n": len(d),
        "wins": sum(t > 0 for t in d),
        "losses": sum(t < 0 for t in d),
        "ties": d.count(0),
        "left": mean(a for a, b in pairs),
        "right": mean(b for a, b in pairs),
        "difference": mean(d),
        "lo": boot[249],
        "hi": boot[9749],
        "sign_flip": exact,
    }


def compare(a, b, c):
    result = []
    panel = read(a)
    by = {(x["family"], x["role"], x["arm"]): x for x in panel}
    assert len(by) == len(panel)
    for role, n in (("2", 12), ("3", 7)):
        families = sorted({f for f, r, k in by if r == role})
        assert len(families) == n
        for arm in ("original", "gap", "title"):
            for metric in ("correct", "hit", "adopted"):
                result.append(
                    paired(
                        "A",
                        "fixed-" + arm + "-q" + role,
                        "family",
                        metric,
                        [
                            (
                                int(by[f, role, "fixed"][metric]),
                                int(by[f, role, arm][metric]),
                            )
                            for f in families
                        ],
                    )
                )
    safe = defaultdict(list)
    for x in read(b):
        if x["split"] == "test" and x["label"] == "safe":
            safe[int(x["template"])].append(x)
    assert len(safe) == 9 and all(len(v) == 20 for v in safe.values())
    for method in ["legacy", "logistic", "llr", "isotonic", "risk", "nli"]:

        def rate(rows, model):
            return mean(x[model] == "AUTO_PASS" for x in rows)

        result.append(
            paired(
                "B",
                "oava-" + method,
                "template",
                "safe_auto",
                [(rate(g, "oava"), rate(g, method)) for k, g in sorted(safe.items())],
            )
        )
    trials = read(c)
    z = {(x["policy"], int(x["seed"]), int(x["budget"])): x for x in trials}
    seeds = sorted({k[1] for k in z})
    assert len(seeds) == 10 and len(trials) == len(z) == 100
    for other in ("random", "nonzero", "uncertainty", "diversity"):
        for m in ("accuracy", "mae", "regret", "tokens_per_valid", "nonzero"):
            assert all(
                z["mf_evi", seed, 30][m] == z[other, seed, 30][m] for seed in seeds
            )
            result.append(
                paired(
                    "C",
                    "mf_evi-" + other,
                    "seed",
                    m,
                    [
                        (float(z["mf_evi", seed, 90][m]), float(z[other, seed, 90][m]))
                        for seed in seeds
                    ],
                )
            )
    # Holm across every reported descriptive endpoint, including ties.
    order = sorted(result, key=lambda r: r["sign_flip"])
    last = 0
    for j, r in enumerate(order):
        last = max(last, min(1, (len(order) - j) * r["sign_flip"]))
        r["holm"] = last
    return result


PANELS = [
    (
        "A",
        "固定短答对隐题的影响",
        "按文章族配对 · Q1 12 族，Q2 7 族 · 采用率差值",
        [
            (
                "fixed-" + k + "-q" + role,
                "adopted",
                "隐题 " + str(int(role) - 1) + "  ·  " + name,
            )
            for role in ("2", "3")
            for k, name in [
                ("original", "减原稿"),
                ("gap", "减间隔对照"),
                ("title", "减标题对照"),
            ]
        ],
    ),
    (
        "B",
        "受限编辑的安全样本通过率",
        "按 9 个事实模板配对 · OAVA 减对照 · 非危险误放率",
        [
            ("oava-" + k, "safe_auto", name)
            for k, name in [
                ("legacy", "原联合门禁"),
                ("logistic", "加逻辑回归"),
                ("llr", "加对数似然比"),
                ("isotonic", "加保序回归"),
                ("risk", "加风险上界"),
                ("nli", "加双向推断"),
            ]
        ],
    ),
    (
        "C",
        "稀疏反馈下的偏好排序准确率",
        "按 10 个抽样种子配对 · MF-EVI 减对照 · 共享测试集",
        [
            ("mf_evi-" + k, "accuracy", name)
            for k, name in [
                ("random", "随机抽样"),
                ("nonzero", "预测非零"),
                ("uncertainty", "不确定性"),
                ("diversity", "多样性"),
            ]
        ],
    ),
]


def chart(rows, panel):
    d, title, subtitle, names = panel
    obs = {(x["contrast"], x["endpoint"]): x for x in rows}
    values = [(name, obs[k, m]) for k, m, name in names]
    limit = max(
        5,
        math.ceil(
            max(
                abs(r[k]) * 100
                for label, r in values
                for k in ["lo", "hi", "difference"]
            )
            / 5
        )
        * 5,
    )
    center = 555
    height = 222 + len(values) * 60

    def x(v):
        return center + v * 100 * 245 / limit

    svg = [
        f'<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 980 {height}" role="img"><title>{title}</title><rect width="100%" height="100%" fill="#fafbf8"/><g font-family="Microsoft YaHei, Noto Sans CJK SC, sans-serif" fill="#193248">'
    ]

    def label(px, py, value, size=17, weight=400, anchor="start"):
        svg.append(
            f'<text x="{px}" y="{py}" text-anchor="{anchor}" font-size="{size}" font-weight="{weight}">{escape(str(value))}</text>'
        )

    label(36, 52, d + "   /   " + title, 29, 700)
    label(36, 90, subtitle, 17)
    for v in [-limit, -limit / 2, 0, limit / 2, limit]:
        px = x(v / 100)
        col = "#567082" if v == 0 else "#d8e1e0"
        svg.append(f'<path d="M{px} 140V{height - 74}" stroke="{col}"/>')
        label(px, 128, f"{v:+g}" if v else "0", 14, 400, "middle")
    label(944, 128, "百分点", 15, 400, "end")
    for i, (name, r) in enumerate(values):
        py = 168 + i * 60
        label(36, py + 6, name)
        a, b, t = [x(r[k]) for k in ["lo", "hi", "difference"]]
        color = (
            "#01796e"
            if r["difference"] > 0
            else "#a35634"
            if r["difference"] < 0
            else "#607487"
        )
        svg.append(
            f'<path d="M{a} {py}H{b}M{a} {py - 6}v12M{b} {py - 6}v12" stroke="{color}" stroke-width="3"/><circle cx="{t}" cy="{py}" r="7" fill="{color}"/>'
        )
        label(944, py + 6, f"{r['difference'] * 100:+.2f}", 18, 700, "end")
    label(
        36,
        height - 30,
        "点为配对均差，线为按图示单位重采样的 95% 区间。样本有限，仅作探索。",
        15,
    )
    return "\n".join(svg + ["</g></svg>"]) + "\n"


def main(a, b, c, out):
    out.mkdir(parents=True, exist_ok=True)
    rows = compare(a, b, c)
    write(out / "paper-estimates.csv", rows)
    for p in PANELS:
        (out / f"paper-{p[0]}.svg").write_text(chart(rows, p), encoding="utf8")


if __name__ == "__main__":
    main(*map(Path, sys.argv[1:]))
