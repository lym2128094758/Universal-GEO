"""Fictional examples for direct review. Full text is never collected from Studio."""

import csv
import difflib
import html
import json
import sys
from collections import Counter
from itertools import combinations
from pathlib import Path
from statistics import mean

from geo.studio.engine_v1 import OBJECTIVES, compile_plan
from geo.studio.engine_v3_lab import (
    compile_v2,
    diagnose,
    experiment,
    grams,
    registry,
)
from scripts.engine_v2_cases import SECTORS, cases


def examples():
    for i, (sector, kind, t, qs) in enumerate(list(cases())[:12]):
        name = SECTORS[i // 2][1]
        if i % 2 == 0:
            title = name + "服务说明。"
            t = (
                title
                + "本说明介绍受理流程。"
                + name
                + "的资料由服务中心保管。"
                + t.split("\n\n")[1]
                + "\n\n"
                + name
                + "的咨询窗口位于接待处。"
            )
        else:
            t += (
                "\n\n"
                + name
                + "在标准模式下的演示时长为20分钟。"
                + name
                + "在节能模式下的演示时长为30分钟。"
                + name
                + "的演示记录保留至2027年。"
            )
            qs = qs + [
                name + "在标准模式下的演示时长是多少？",
                name + "在节能模式下的演示时长是多少？",
            ]
        yield sector, kind, t, qs
    for i in (12, 13, 14, 23):
        yield list(cases())[i]
    yield (
        "联合",
        "多步",
        "星澄中心是独立登记机构。核验记录由档案室保存。星澄馆在标准模式下的演示时长为20分钟。青枝服务台位于北馆二楼。北馆开放日期由管理处发布。",
        [
            "青枝服务台在哪里？",
            "星澄馆在标准模式下的演示时长是多少？",
            "什么是星澄中心？",
        ],
    )
    yield (
        "联合",
        "术语",
        "春波学堂是教学服务中心。春波教育服务中心简称春波学堂。春波学堂又称春波讲堂。来源：《春波服务说明》记载，春波学堂提供咨询。春波学堂仅在周六开放。",
        ["什么是春波学堂？", "春波学堂提供什么？", "春波学堂何时开放？"],
    )


def make(i, t, qs):
    p = compile_plan(
        {"text": t, "format": "markdown", "frozen": []},
        {
            "queries": qs,
            "revision": 1,
            "stamp": "fixture",
            "scope": "",
            "name": f"案例{i}",
            "paused": False,
        },
        [],
        OBJECTIVES[0],
        True,
    )
    p["task"] = f"fictional-{i}"
    for j, u in enumerate(p["actions"]):
        u["slot"] = f"case-{i}-{j}"
    return p


def write(path, fields, data):
    with path.open("w", encoding="utf8", newline="") as f:
        w = csv.writer(f, lineterminator="\n")
        w.writerow(fields.split("|"))
        w.writerows(data)


def run(out):
    out.mkdir(exist_ok=True, parents=True)
    cards, _ = registry()
    records = []
    pages = []
    div = []
    trials = []
    ops = Counter()
    rank = Counter()
    atoms = []
    for i, (sector, kind, t, qs) in enumerate(examples(), 1):
        p = make(i, t, qs)
        d = diagnose(p)
        z = experiment(p, [], "auto", 2)
        picks = [c["id"] for c in d["cards"] if c["recommended"]]
        slots = [u["slot"] for u in p["actions"]]
        prompt = (
            compile_v2(
                p,
                [next((a for a in picks if a in (1, 2, 5, 6, 7, 8, 9, 14)), 2)],
                slots,
                ["分段", "整篇", "逐轮", "修复"][i % 4],
            )["instruction"]
            if slots and not d["blocked"] and p["external"]
            else "无可交接原句"
        )
        if i <= 12:
            assert "白名单" in prompt
        body = [
            f"# 例 {i} · {sector} · {kind}（虚构）",
            "## 原稿",
            t,
            "## 目标问题",
            *qs,
            "## 诊断和推荐",
            f"提取 {len(d['structure']['claims'])} 条候选事实。" + d["blocked"],
            *[
                "- "
                + c["name"]
                + " · "
                + c["reason"]
                + ("，需前置 " + str(c["requires"]) if c["requires"] else "")
                for c in d["cards"]
            ],
            "## 可复制指令",
            prompt,
            "## 逐稿对照",
            "下列变化只反映设计问题在固定原文和关键词检索中的原句可见度与词项代理，引用、商业采用及人工评价均未观测。",
        ]
        valid = set()
        seen = set()
        bodies = []
        edits = set()
        org = set()
        for row in z["rows"]:
            gate = row["gate"]
            op = row["op"]
            seen.update(row["ids"])
            ops[op] += 1
            if row["eligible"]:
                valid.update(row["ids"])
                rank[op] += 1
            s = row["text"]
            edit = (
                "组合"
                if "+" in op
                else "前移"
                if op == "R3.lead"
                else "问答"
                if gate["operation"] in ("qa", "faq", "coverage", "long_qa")
                else "表格"
                if "|" in s
                else "分段"
                if op.endswith("bind_block")
                else "提取"
                if 2 in row["ids"]
                else "原位标记"
            )
            edits.add(edit)
            org.add((edit, tuple(tuple(a) for a in gate["spans"])))
            bodies.append((row["ids"], grams(s)))
            diff = "\n".join(
                difflib.unified_diff(
                    t.splitlines(),
                    s.splitlines(),
                    fromfile="原文",
                    tofile="预览",
                    lineterm="",
                )
            )
            body.extend(
                [
                    "### " + op,
                    s,
                    f"结构 {gate['shadow']}，整稿 {gate['wp13']}，入排 {row['eligible']}。原因 {gate['reasons'] + gate['findings']}。逐题分差（末项如有为非目标探针）{[round(a, 6) for a in row['changes']]}，均值 {row['gain']:.6f}。",
                    "    " + diff.replace("\n", "\n    "),
                ]
            )
            trials.append(
                [
                    i,
                    op,
                    edit,
                    row["eligible"],
                    gate["wp13"],
                    gate["shadow"],
                    row["gain"],
                    row["non_target"],
                    row["cost"],
                ]
            )
        sim = [
            len(x & y) / len(x | y)
            for (a, x), (b, y) in combinations(bodies, 2)
            if a != b
        ]
        div.append(
            [
                i,
                sector,
                kind,
                z["raw"],
                len(z["rows"]),
                len({x["op"] for x in z["rows"]}),
                len(seen),
                len(edits),
                len(org),
                sum(x["eligible"] for x in z["rows"]),
                len(valid),
                int(z["chosen"] != t),
                mean(sim) if sim else None,
            ]
        )
        body += ["## 试验选择（未批准）", z["reason"], z["chosen"]]
        if i <= 12:
            records.append(
                {
                    "case": i,
                    "article": t,
                    "questions": qs,
                    "prompt": prompt,
                    "diagnosis": d["cards"],
                    "experiment": z,
                }
            )
            pages.append(
                "\n".join(line.rstrip() for line in "\n\n".join(body).splitlines())
            )
    for n, c in cards.items():
        for a in c["atoms"]:
            atoms.append(
                [
                    a["operation_id"],
                    n,
                    a["name"],
                    a["target_scope"],
                    a["operation_version"],
                    " / ".join(c["research"]),
                    "仅关联父策略，不能等同执行",
                    "未调度生产契约",
                ]
            )
    write(
        out / "atoms.csv",
        "注册ID|策略|原名|范围|版本|研究映射|兼容|新实验室正式执行",
        atoms,
    )
    write(
        out / "diversity.csv",
        "例|领域|类型|生成|文本|操作|策略|编辑方式|组织方式与定位|合格|入排策略|选择改稿|跨策略二元组相似",
        div,
    )
    write(
        out / "trials.csv",
        "例|研究操作|编辑方式|入排|整稿|结构|代理变化|非目标变化|当前步源字数",
        trials,
    )
    (out / "cases.json").write_text(
        json.dumps(records, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    (out / "cases.md").write_text("\n\n".join(pages) + "\n", encoding="utf8")
    (out / "cases.html").write_text(
        '<!doctype html><html lang="zh"><meta charset="utf-8"><title>策略实验记录</title><style>body{font:17px/1.7 system-ui;margin:auto;max-width:960px;padding:2em;color:#153339}summary{cursor:pointer;padding:1em;background:#eef6f4;margin:8px}pre{white-space:pre-wrap;overflow-wrap:anywhere;font:inherit}</style><h1>十二篇虚构文章 · 策略实验</h1>'
        + "".join(
            "<details><summary>"
            + html.escape(s.splitlines()[0])
            + "</summary><pre>"
            + html.escape(s)
            + "</pre></details>"
            for s in pages
        )
        + "</html>",
        encoding="utf8",
    )
    print(len(trials), ops, rank)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
