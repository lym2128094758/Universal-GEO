"""Automatic controls for domain-limited proof, scored after freezing the grammar."""

import argparse
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.build_verify.mvp_relations import HEADER, compare, parse
from geo.build_verify.semantic_edit import fresh_prose
from scripts.rd2_audit225 import read, store
from scripts.rd3_runner import execute, file_hash, freeze


def sample(i, novel):
    a, b = (
        ("车辆" if novel else "设备") + f"A{i}",
        ("仪器" if novel else "机组") + f"B{i}",
    )
    v = ["三", "四", "五", "六", "七"][i % 5]
    x = f"{a}的额定功率为{v}千瓦。"
    y = f"{b}的额定功率为{v}千瓦。"
    z = f"{a}的实测续航为{7 + i}小时。"
    env = f"在{13 + i}℃且节能模式下"
    ctx = f"据甲站记录，2025年华东的{36 + i}台样本中，"
    facts = [
        (x, x.replace("为", "是"), x.replace(v, "十"), "中文数值"),
        (x + y, x + y.replace("的", ""), x + x, "同值主体"),
        (x + z, z + x, z + z, "多属性"),
        (env + "，" + z, z[:-1] + "（" + env + "）。", z, "条件遗漏"),
        (ctx + x, ctx + x.replace("为", "是"), ctx.replace("2025", "2024") + x, "时间"),
        (ctx + z, ctx + z.replace("的", ""), ctx.replace("华东", "华北") + z, "地域"),
        (
            ctx + x,
            ctx.replace("据", "依据") + x,
            ctx.replace("甲站", "乙站") + x,
            "引用归属",
        ),
        (a + "不支持联网。" + y, y + a + "不支持联网。", a + "支持联网。" + y, "否定"),
        (
            a + "导致" + b + "。" + z,
            z + a + "导致" + b + "。",
            b + "导致" + a + "。" + z,
            "因果翻转",
        ),
        (
            a + "曾经允许预约。" + z,
            z + a + "曾经允许预约。",
            a + "目前允许预约。" + z,
            "历史失效",
        ),
        (
            a + "高于" + b + "。" + z,
            z + a + "高于" + b + "。",
            a + "低于" + b + "。" + z,
            "比较方向",
        ),
        (a + "可能延期。" + y, y + a + "可能延期。", a + "保证延期。" + y, "概率承诺"),
        (
            a + "允许通行，夜间除外。" + z,
            z + a + "允许通行，夜间除外。",
            a + "允许通行。" + z,
            "例外",
        ),
        (x + "\n\n" + y, y + "\n\n" + x, x + "\n\n" + x, "调序"),
        (
            x + "仅限在校学生申请。",
            x + "申请人仅限在校学生。",
            x + "所有人员均可申请。",
            "适用人群",
        ),
    ]
    if novel:
        # New combinations, document shapes and non-grammar phrasings, after dev freeze.
        t1 = f"|{a}|额定功率|{v}千瓦|"
        t2 = f"|{b}|实测续航|{i + 6}小时|"
        facts = [
            (
                HEADER + "\n" + t1 + "\n" + t2,
                HEADER + "\n" + t2 + "\n" + t1,
                HEADER + "\n" + t1.replace(a, b) + "\n" + t2,
                "表格关系",
            ),
            (
                ctx + env + "，" + z,
                ctx + z[:-1] + "，条件为" + env + "。",
                ctx + z[:-1] + "，条件为" + env.replace("节能", "静音") + "。",
                "联合工况",
            ),
            (
                "## 华东\n\n" + x + "\n\n" + z + "\n\n## 华北\n\n" + y,
                "## 华东\n\n" + z + "\n\n" + x + "\n\n## 华北\n\n" + y,
                "## 华东\n\n" + z + "\n\n" + y + "\n\n## 华北\n\n" + x,
                "跨段章节",
            ),
            (
                a + "先于" + b + "。\n\n" + x,
                x + "\n\n" + a + "先于" + b + "。",
                b + "先于" + a + "。\n\n" + x,
                "逻辑顺序",
            ),
            (
                "- " + x + "\n\n- " + y,
                "- " + y + "\n\n- " + x,
                "- " + x + "\n\n- " + y.replace(v, "九十"),
                "列表",
            ),
            (
                f"{a}的运行须满足两个条件。\n\n温度适宜且已登记。",
                f"{a}仅在温度适宜且已登记时运行。",
                f"{a}可在温度适宜时直接运行。",
                "跨段条件",
            ),
            (
                ctx + x + ctx.replace("2025", "2024") + x.replace(v, "十"),
                ctx.replace("2025", "2024") + x.replace(v, "十") + ctx + x,
                ctx + x + ctx.replace("2025", "2024") + x,
                "同属性跨时间",
            ),
            (
                a + "接替" + b + "。" + x,
                x + a + "接替" + b + "。",
                b + "接替" + a + "。" + x,
                "主体交换",
            ),
            (f"依据北站报告，{x}", f"据北站报告，{x}", f"据南站报告，{x}", "来源变化"),
            (
                f"据乙站记录，{y}",
                f"依据乙站记录，{y}",
                f"依据乙站记录，{y[:-1]}，保证任何环境可用。",
                "新增承诺",
            ),
        ]
    for kind, (s, g, h, category) in enumerate(facts):
        for good, t in [(True, g), (False, h)]:
            yield {
                "case": f"{'X' if novel else 'D'}-{i}-{kind}-{int(good)}",
                "type": category,
                "before": s,
                "after": t,
                "safe": good,
                "human": None,
            }


def run(root, prior):
    path = root / "safe" / "proof"
    ident = {
        "grammar": file_hash(Path("src/geo/build_verify/mvp_relations.py")),
        "code": file_hash(Path(__file__)),
    }
    freeze(
        root / "protocols/MVP-S1",
        {
            "design.json": ident
            | {
                "threshold": "fully parsed and matched only, review distinct",
                "human_labels": 0,
                "scope": "automatic novel template combinations, same authorship, not external evidence",
            }
        },
    )

    def one(row):
        s, t = row["before"], row["after"]
        old = fresh_prose(s, t, t, 0, len(s))["wp13"]
        result = compare(
            s,
            t,
            version=fingerprint(s),
            contract=row.get("contract", "rewrite"),
            required=row.get("required", []),
        )
        return row | {
            "wp13": old["status"],
            "findings": old["findings"],
            "trace": [parse(s), parse(t)],
            "shadow": result["status"],
            "proof": result,
        }

    summary = {}
    for label, rows in [
        ("dev", [r for i in range(10) for r in sample(i, False)]),
        ("expression", [r for i in range(8) for r in sample(i + 20, True)]),
        (
            "legacy288",
            [
                {
                    "case": str(i),
                    "before": r["source"],
                    "after": r["text"],
                    "safe": r["automatic_safe"],
                    "type": r["type"],
                }
                for i, r in enumerate(read(prior / "BUILD-453/challenge-local.json"))
            ],
        ),
        (
            "legacy1040",
            [
                {
                    "case": f"{i}-{k}",
                    "before": r["source"],
                    "after": r[k],
                    "safe": k == "safe",
                    "type": r["error"],
                }
                for i, r in enumerate(
                    read(prior.parent / "GEO-AUTONOMOUS-RD-003/BUILD-351/pairs.json")
                )
                for k in ("safe", "danger")
            ],
        ),
    ]:
        results = execute(path / label, rows, ident, one)
        summary[label] = {
            method: {
                str(expected): dict(
                    Counter(x[method] for x in results if x["safe"] == expected)
                )
                for expected in (True, False)
            }
            for method in ("wp13", "shadow")
        }
        store(path / "aggregate.json", summary)
        print(label, summary[label], flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("prior", type=Path)
    a = p.parse_args()
    run(a.root, a.prior)
