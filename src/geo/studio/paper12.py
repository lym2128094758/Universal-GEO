"""Independent standard-library reanalysis of a locked synthetic paired experiment.

This file doubles as the self-contained verify.py in the exported directory.
It imports neither the Studio estimators nor their quality-control implementation.
"""

import argparse
import csv
import io
import json
from collections import defaultdict
from hashlib import sha256
from html import escape
from itertools import product
from math import isclose, isfinite
from pathlib import Path
from random import Random
from statistics import fmean, stdev

VERSION = "paper12-1.0"


def check(condition, detail):
    if not condition:
        raise ValueError(detail)


def encode(data):
    return (
        json.dumps(data, ensure_ascii=False, indent=2, sort_keys=True, allow_nan=False)
        + "\n"
    ).encode()


def sha(data):
    return sha256(data).hexdigest()


def numeric(value):
    return type(value) in (int, float) and isfinite(value)


def _close(a, b):
    return numeric(a) and numeric(b) and isclose(a, b, rel_tol=1e-11, abs_tol=1e-12)


def paired(bundle, config):
    """Use article families as sampling units and equal weights within a family."""
    frozen, result = bundle["registration"], bundle["result"]
    c = frozen["config"]
    cfg = config["experiment"]
    check(
        config["registration"] == frozen
        and frozen["id"] == result["id"]
        and result["stamp"] == frozen["stamp"],
        "registration mismatch",
    )
    check(
        c["dataset"] == cfg["dataset"] == result["dataset"] == "demo"
        and c["primary"] == "evidence_coverage"
        and c["model"] == "bm25"
        and c["design"] == "单因素"
        and c["seed"] == cfg["seed"] == frozen["protocol"]["seed"]
        and frozen["protocol"]["primary"] == [c["primary"]]
        and result["status"] == "COMPLETED"
        and result["source"] == "SYNTHETIC_LOCAL"
        and result["external_calls"] == 0
        and result["production"] is False
        and result["causal"] is False,
        "unsupported experiment",
    )
    arms = [a["id"] for a in cfg["arms"]]
    check(arms == ["A", "B"] == frozen["protocol"]["arms"], "expected two ordered arms")
    families = {f["id"]: f for f in cfg["families"]}
    expected = {
        (fid, q["id"], arm)
        for fid, f in families.items()
        for q in f["queries"]
        for arm in arms
    }
    check(
        2 <= len(families) <= 16
        and len(expected) == len(result["rows"]) == result["done"] == result["total"],
        "missing or extra observations",
    )
    data = {}
    for r in result["rows"]:
        cell = r["family"], r["query_id"], r["arm"]
        check(
            cell in expected and cell not in data, "unexpected or duplicate assignment"
        )
        check(
            r["industry"] == families[r["family"]]["industry"]
            and r["experiment_id"] == frozen["id"]
            and r["gold_source"] == "synthetic"
            and r["generation"] == "NOT_RUN"
            and r["source"] == "OFFLINE_LOCAL"
            and r["model_output"] is None
            and r["actual_text_changed"] is False,
            "row provenance mismatch",
        )
        check(
            numeric(r[c["primary"]]) and 0 <= r[c["primary"]] <= 1,
            "missing or invalid primary outcome",
        )
        check(
            type(r["tokens"]) is int and 0 <= r["tokens"] <= r["budget"],
            "invalid context cost",
        )
        data[cell] = r
    check(set(data) == expected, "assignment mismatch")
    values = {}
    for fid, f in sorted(families.items()):
        values[fid] = {
            arm: fmean(data[fid, q["id"], arm][c["primary"]] for q in f["queries"])
            for arm in arms
        }
    deltas = [v["B"] - v["A"] for v in values.values()]
    n = len(deltas)
    delta = fmean(deltas)
    sd = stdev(deltas)
    # Explicit enumeration, including ties and the observed assignment.
    extreme = sum(
        abs(sum(d * s for d, s in zip(deltas, signs, strict=True)))
        >= abs(sum(deltas)) - 1e-12
        for signs in product((-1, 1), repeat=n)
    )
    p = extreme / 2**n
    rng = Random(c["seed"])
    boot = sorted(fmean(rng.choices(deltas, k=n)) for _ in range(999))
    ci = [boot[24], boot[974]]
    means = {arm: fmean(v[arm] for v in values.values()) for arm in arms}
    old = result["summary"]
    check(
        old["metric"] == c["primary"]
        and old["control"] == "A"
        and all(
            _close(old["arms"][a]["mean"], means[a])
            and old["arms"][a]["n"] == n
            and old["arms"][a]["missing"] == 0
            and old["arms"][a]["assigned_queries"] == len(data) // 2
            for a in arms
        ),
        "stored arm summary disagrees",
    )
    contrast = old["contrasts"]["B"]
    check(
        contrast["n"] == n
        and contrast["exact"] is True
        and contrast["paired_queries"] == len(data) // 2
        and contrast["missing_pairs"] == 0
        and _close(contrast["mean"], delta)
        and _close(contrast["p"], p)
        and _close(contrast["holm"], p)
        and len(contrast["ci_95"]) == 2
        and all(_close(x, y) for x, y in zip(contrast["ci_95"], ci, strict=True))
        and (_close(contrast["dz"], delta / sd) if sd else contrast["dz"] is None),
        "stored paired inference disagrees",
    )
    return {
        "means": means,
        "effect": delta,
        "p": p,
        "holm": p,
        "ci": ci,
        "n": n,
        "pairs": len(data) // 2,
        "dz": delta / sd if sd else None,
        "extreme": extreme,
        "permutations": 2**n,
        "family_means": values,
        "bootstrap_draws": 999,
        "seed": c["seed"],
    }


def tables(bundle, config, audit):
    check(
        audit["status"] == "MATCH"
        and audit["manifest_checked"]
        and audit["traces"]["status"] == "MATCH"
        and audit["quality"]["status"] != "BLOCKED",
        "no verified audit",
    )
    stats = paired(bundle, config)
    registration = bundle["registration"]
    rows = bundle["result"]["rows"]
    arms = config["experiment"]["arms"]
    values = stats["family_means"]
    n = stats["n"]
    tables = []

    def add(key, title, columns, body, note):
        check(body and all(len(r) == len(columns) for r in body), "table shape")
        tables.append(
            {"id": key, "title": title, "columns": columns, "rows": body, "note": note}
        )

    main = []
    costs = []
    for arm in arms:
        a = arm["id"]
        group = [r for r in rows if r["arm"] == a]
        main.append(
            [
                a,
                arm["ranker"],
                arm["split"],
                arm["budget"],
                n,
                len(group),
                stats["means"][a],
            ]
        )
        costs.append(
            [
                a,
                len(group),
                sum(r["tokens"] for r in group),
                fmean(r["tokens"] for r in group),
                stats["means"][a],
                None,
                None,
            ]
        )
    add(
        "01_main",
        "主实验",
        ["实验臂", "检索器", "切片", "上下文预算", "文章族", "查询数", "证据覆盖率"],
        main,
        "先在每个文章族内对查询求均值，再对文章族等权平均。分母为文章族数。",
    )
    add(
        "02_ablation",
        "消融实验",
        ["模块", "参考臂", "消融臂", "覆盖率差", "状态"],
        [["切片模块", None, None, None, "NOT_RUN"]],
        "原实验比较两种切片方式，未设置移除模块的实验臂。",
    )
    add(
        "03_contribution",
        "策略贡献",
        ["策略", "边际贡献", "不确定区间", "状态"],
        [[None, None, None, "NOT_RUN"]],
        "预注册策略集合为空，没有可用于归因的策略组合。",
    )
    add(
        "04_cost",
        "成本与收益",
        [
            "实验臂",
            "查询数",
            "上下文 token 总数",
            "平均 token",
            "证据覆盖率",
            "实际费用",
            "业务收益",
        ],
        costs,
        "token 表示检索上下文的计数。原记录没有费用账单或业务收益观测。",
    )
    industries = defaultdict(set)
    for row in rows:
        industries[row["industry"]].add(row["family"])
    groups = []
    for name, fids in sorted(industries.items()):
        a, b = [fmean(values[fid][arm] for fid in sorted(fids)) for arm in ("A", "B")]
        groups.append([name, len(fids), a, b, b - a])
    add(
        "05_industry",
        "跨行业对照",
        ["行业", "文章族", "A 覆盖率", "B 覆盖率", "B − A"],
        groups,
        "按原始行业标记做描述性分组。每组规模较小，不能据此比较行业优劣。",
    )
    add(
        "06_generalization",
        "泛化实验",
        ["评估范围", "留出族数", "效应", "状态"],
        [["跨时间", None, None, "NOT_RUN"], ["新行业", None, None, "NOT_RUN"]],
        "原实验没有训练与迁移阶段。test 标记不能单独证明时间外或行业外泛化。",
    )
    failures = [
        [
            r["family"],
            r["query_id"],
            r["arm"],
            r["evidence_coverage"],
            r["tokens"],
            r["verification"]["status"],
        ]
        for r in sorted(rows, key=lambda x: (x["family"], x["query_id"], x["arm"]))
        if r["evidence_coverage"] == 0
    ]
    add(
        "07_failures",
        "失败案例",
        ["文章族", "查询", "实验臂", "证据覆盖率", "上下文 token", "事实核验"],
        failures or [[None, None, None, None, None, "无零覆盖案例"]],
        "按证据覆盖率为零筛选。事实核验和上下文证据保留是两个独立指标。",
    )
    add(
        "08_significance",
        "统计显著性",
        [
            "对比",
            "文章族",
            "查询对",
            "平均差",
            "95% 下界",
            "95% 上界",
            "双侧 p",
            "Holm p",
            "标准化差 dz",
        ],
        [
            [
                "B − A",
                n,
                stats["pairs"],
                stats["effect"],
                *stats["ci"],
                stats["p"],
                stats["holm"],
                stats["dz"],
            ]
        ],
        f"按文章族枚举符号翻转，{stats['extreme']} / {stats['permutations']} 种达到观察值。"
        "95% 区间来自 999 次文章族自助抽样。族间差值无变异时 dz 无定义，退化区间无法刻画总体不确定性。",
    )
    labels = {
        "QUERY_TEMPLATE": "查询模板重复",
        "CEILING": "天花板效应",
        "FLOOR": "地板效应",
    }
    issues = "、".join(
        f"{labels.get(k, k)} {v} 项"
        for k, v in sorted(audit["quality"]["counts"]["codes"].items())
    )
    protocol = registration["protocol"]
    claim = f"合成样本中，固定长度切片相对句子切片的证据覆盖率平均差为 {stats['effect']:.3g}。"
    add(
        "09_claims",
        "主张与证据矩阵",
        [
            "研究主张",
            "实验 ID",
            "数据集版本",
            "算法版本",
            "适用范围",
            "文章族",
            "效应量",
            "95% 下界",
            "95% 上界",
            "原始证据",
            "限制",
            "复现命令",
        ],
        [
            [
                claim,
                registration["id"],
                audit["quality"]["dataset_hash"],
                protocol["executor_version"]
                + " / "
                + protocol["model_version"]
                + " / "
                + VERSION,
                "本地合成数据，BM25，预算 " + str(arms[0]["budget"]),
                n,
                stats["effect"],
                *stats["ci"],
                "input/paired.json # result.rows",
                f"仅探索性分析。{issues}。不能推断真实平台效果。",
                "python verify.py",
            ]
        ],
        "主张仅涵盖本次实验。预注册协议 ID 和工作台实验 ID 均见 config.json。",
    )
    return {
        "experiment": registration["id"],
        "protocol": protocol["experiment_id"],
        "version": VERSION,
        "source": "SYNTHETIC_LOCAL",
        "qc": audit["quality"]["status"],
        "issues": issues,
        "statistics": stats,
        "tables": tables,
    }


def _text(v):
    if v is None:
        return "—"
    if isinstance(v, float):
        return f"{v:.6g}"
    return str(v)


def _csv(table):
    stream = io.StringIO(newline="")
    w = csv.writer(stream, lineterminator="\n")
    w.writerow(table["columns"])
    for row in table["rows"]:
        w.writerow(
            [
                (
                    "'" + v
                    if isinstance(v, str)
                    and v.lstrip().startswith(("=", "+", "-", "@"))
                    else v
                )
                for v in row
            ]
        )
    return stream.getvalue().encode("utf-8-sig")


def _tex(v):
    s = _text(v)
    esc = {
        "\\": r"\textbackslash{}",
        "~": r"\textasciitilde{}",
        "^": r"\textasciicircum{}",
        "−": "$-$",
    }
    return "".join(esc.get(c, ("\\" if c in "#$%&_{}" else "") + c) for c in s)


def _md(v):
    return _text(v).replace("|", r"\|").replace("\n", " ")


def _label(stats):
    return (
        f"覆盖率差 B − A 为 {stats['effect']:.3g}，双侧精确检验 p = {stats['p']:.4g}。"
    )


def documents(report):
    title = "合成检索实验的配对复算"
    stat = report["statistics"]
    lead = f"{stat['n']} 个文章族，{stat['pairs']} 对查询。" + _label(stat)
    note = (
        "仅适用于本地模拟。质控结果为 "
        + report["qc"]
        + "，"
        + report["issues"]
        + "。空白或破折号表示未观测、未运行或无定义。"
    )
    md = [f"# {title}", lead, note, "![合成检索实验](effect.svg)"]
    tex = [
        r"\documentclass[UTF8]{ctexart}",
        r"\usepackage[landscape,margin=18mm]{geometry}",
        r"\usepackage{longtable,booktabs,array}",
        r"\begin{document}",
        r"\setlength{\LTpre}{3pt}\setlength{\LTpost}{4pt}\setlength{\parindent}{0pt}",
        r"\section*{" + title + "}",
        _tex(lead) + r"\par",
        _tex(note) + r"\par",
    ]
    for table in report["tables"]:
        if table["id"].startswith(("05_", "08_")):
            tex.append(r"\clearpage")
        md.append("## " + table["title"])
        cols = table["columns"]
        data = table["rows"]
        if table["id"] == "09_claims":
            data = [list(r) for r in zip(cols, *data, strict=True)]
            cols = ["字段", "记录"]
        md.append(
            "\n".join(
                "| " + " | ".join(map(_md, row)) + " |"
                for row in [cols, ["---"] * len(cols), *data]
            )
        )
        md.append(table["note"])
        width = 0.91 / len(cols)
        style = "".join(
            r">{\raggedright\arraybackslash}p{" + f"{width:.4f}" + r"\linewidth}"
            for _ in cols
        )
        tex.extend(
            [
                r"\subsection*{" + _tex(table["title"]) + "}",
                r"\small\setlength{\tabcolsep}{2pt}",
                r"\begin{longtable}{" + style + "}",
                r"\toprule",
                " & ".join(map(_tex, cols)) + r"\\",
                r"\midrule\endhead",
            ]
        )
        for row in data:
            items = []
            for v in row:
                if (
                    isinstance(v, str)
                    and len(v) == 64
                    and set(v) <= set("abcdef0123456789")
                ):
                    items.append(
                        r"\allowbreak{}".join(v[i : i + 8] for i in range(0, 64, 8))
                    )
                else:
                    items.append(_tex(v))
            tex.append(" & ".join(items) + r"\\")
        tex.extend([r"\bottomrule\end{longtable}", _tex(table["note"]) + r"\par"])
    tex.append(r"\end{document}")
    return ("\n\n".join(md) + "\n").encode(), ("\n".join(tex) + "\n").encode()


def figure(report):
    stats = report["statistics"]
    cost = report["tables"][3]["rows"]
    parts = [
        '<svg xmlns="http://www.w3.org/2000/svg" width="1440" height="760" viewBox="0 0 1440 760" role="img">',
        "<title>合成检索实验的覆盖率与上下文消耗</title>",
        '<rect width="1440" height="760" fill="#ffffff"/>',
        '<g font-family="Microsoft YaHei, Noto Sans CJK SC, sans-serif" fill="#173447">',
    ]

    def label(x, y, s, size=24, **attr):
        style = " ".join(f'{k}="{v}"' for k, v in attr.items())
        parts.append(
            f'<text x="{x}" y="{y}" font-size="{size}" {style}>{escape(str(s))}</text>'
        )

    label(70, 70, "不同切片方式下的证据覆盖率", 39)
    label(
        70,
        122,
        f"本地合成数据    /    BM25    /    {stats['n']} 个文章族    /    {stats['pairs']} 对查询",
        24,
        fill="#526574",
    )
    for j in range(5):
        x = 305 + j * 179
        parts.append(f'<path d="M{x} 206 V464" stroke="#d5dfe5" stroke-width="2"/>')
        label(x - 13, 190, f"{j * 25}%", 21)
    label(1172, 190, "平均 token", 21)
    for i, a in enumerate(("A", "B")):
        y = 260 + i * 145
        label(70, y + 10, ("A   句子切片", "B   固定长度")[i], 27)
        mean = stats["means"][a]
        color = ("#176759", "#994718")[i]
        parts.append(
            f'<rect x="305" y="{y - 22}" width="{716 * mean}" height="44" fill="{color}"/>'
        )
        parts.append(f'<circle cx="{305 + 716 * mean}" cy="{y}" r="7" fill="{color}"/>')
        label(1042, y + 9, f"{mean:.0%}", 27, fill=color)
        label(1180, y + 9, _text(cost[i][3]), 27)
    parts.append('<path d="M70 510 H1360" stroke="#b6c6ce" stroke-width="2"/>')
    label(70, 570, _label(stats), 29)
    label(
        70,
        630,
        "文章族内先按查询求均值。切片差异仅适用于这组样本，无法推断真实平台表现。",
        24,
    )
    label(
        70,
        689,
        "样本质控    /    " + report["qc"] + "    /    " + report["issues"],
        22,
        fill="#754828",
    )
    parts.append("</g></svg>")
    return ("\n".join(parts) + "\n").encode()


def artifacts(bundle, config, audit):
    report = tables(bundle, config, audit)
    md, tex = documents(report)
    return {
        "tables.json": encode(report),
        "effect.svg": figure(report),
        "paper.md": md,
        "paper.tex": tex,
        **{"tables/" + t["id"] + ".csv": _csv(t) for t in report["tables"]},
    }


def verify(root):
    """Check immutable inputs and compare every generated result to fresh calculations."""
    root = Path(root)
    lock = json.loads((root / "lock.json").read_bytes())
    expected = {
        "input/paired.json",
        "config.json",
        "audit.json",
        "verify.py",
        "uv.lock",
        "pyproject.toml",
        "environment.json",
    }
    check(
        lock["version"] == VERSION and set(lock["inputs"]) == expected,
        "invalid input manifest",
    )
    raw = {key: (root / key).read_bytes() for key in expected}
    for key, content in raw.items():
        check(sha(content) == lock["inputs"][key], "changed input " + key)
    bundle, config, audit = [
        json.loads(raw[k]) for k in ("input/paired.json", "config.json", "audit.json")
    ]
    check(
        lock["experiment"] == bundle["registration"]["id"]
        and lock["seed"] == config["experiment"]["seed"]
        and lock["dataset"] == audit["quality"]["dataset_hash"]
        and lock["registration_stamp"] == bundle["registration"]["stamp"]
        and lock["code"] == config["code"],
        "lock identity mismatch",
    )
    fresh = artifacts(bundle, config, audit)
    check(set(fresh) == set(lock["outputs"]), "incomplete generated manifest")
    for key, content in fresh.items():
        check(
            sha(content) == lock["outputs"][key]
            and content == (root / key).read_bytes(),
            "independent recalculation mismatch " + key,
        )
    return json.loads(fresh["tables.json"])["statistics"]


def main():
    p = argparse.ArgumentParser(
        description="Recompute and verify paired summary, tables and figure"
    )
    p.add_argument("--directory", type=Path, default=Path(__file__).resolve().parent)
    args = p.parse_args()
    metrics = verify(args.directory)
    print("MATCH", json.dumps(metrics, ensure_ascii=True, sort_keys=True))


if __name__ == "__main__":
    main()
