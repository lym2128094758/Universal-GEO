"""BT005-A08. Controlled Chinese long-context probes, CPU retrieval only."""

import argparse
import hashlib
import json
import re
from collections import defaultdict
from pathlib import Path

import numpy as np
from tokenizers import Tokenizer

from scripts.bt2_environment import model_provider, rank_for
from scripts.bt2_rank_audit import save, write
from scripts.bt4_slices import Units, packed
from scripts.fix001_mechanism import Cosine

METHODS = ("full", "chapter", "bge", "hybrid", "entity", "multi_retrieve")
BUDGETS = (120, 256, 512, 1024)
HAN = re.compile(r"[\u3400-\u4dbf\u4e00-\u9fff]")
PROBES = {
    "condition": (
        "清溪研修馆的夜间研修服务面向哪些人？",
        "清溪研修馆开设夜间研修服务，办理登记后可使用。",
        "夜间研修服务仅限已完成安全培训的在册学员，旁听人员不适用。",
    ),
    "revision": (
        "青禾实训中心目前是否开放周日工坊？",
        "青禾实训中心曾公告周日工坊对外开放。",
        "后续更正公告撤销前述周日工坊开放安排，目前暂停接待。",
    ),
    "coreference": (
        "松林展馆由哪家机构审核讲解人员名单？",
        "松林展馆的讲解安排由白鹭文化社统一管理。",
        "该社负责审核讲解人员名单，并在开放前发布排班。",
    ),
}
TOPICS = (
    "图书整理",
    "公共照明",
    "场地维护",
    "器材编号",
    "志愿者值班",
    "展柜清洁",
    "资料归档",
    "雨季巡查",
    "访客咨询",
    "消防检查",
    "门窗保养",
    "入馆引导",
)


def cases():
    for length in (500, 2000, 5200, 10200):
        for position, fraction in (("front", 0.08), ("middle", 0.47), ("back", 0.78)):
            for kind, (query, anchor, dependency) in PROBES.items():
                lines = []
                n = 0
                while n < length:
                    i = len(lines)
                    topic = TOPICS[i % len(TOPICS)]
                    s = f"第{i + 1}节 {topic}。本节记录{topic}的日常分工，工作人员按月检查相关记录，遇到异常情况应当核对登记表并向负责人报告。"
                    if i % 4 == 1:
                        s = (
                            "清溪研修馆夜间研修服务、青禾实训中心周日工坊、松林展馆讲解安排均收录于本期索引，"
                            f"第{i + 1}次归档仅列出栏目名称和负责登记的部门，不记载服务细则。"
                        )
                    lines.append(s)
                    n += len(HAN.findall(s))
                start = round(fraction * len(lines))
                finish = min(len(lines) + 1, start + max(3, int(0.20 * len(lines))))
                lines.insert(start, anchor)
                lines.insert(finish, dependency)
                yield length, position, kind, query, lines, (anchor, dependency)


def ordering(query, blocks, index):
    keys = list(blocks)
    # A title / leading clause is the only summary used for each chapter.
    summaries = {k: re.split(r"[，。]", s)[0] for k, s in blocks.items()}
    chapter = rank_for("GE-02", query, summaries, None)
    dense = rank_for("GE-03", query, blocks, index)
    hybrid = rank_for("GE-04", query, blocks, index)
    names = re.findall(r"[\u4e00-\u9fff]{2,8}(?:馆|中心|文化社)", query)
    entity = [k for k, s in blocks.items() if any(x in s for x in names)]
    linked = []
    for key in entity:
        owner = re.findall(r"由([\u4e00-\u9fff]{2,8}社)", blocks[key])
        for k, s in blocks.items():
            if owner and (any(o in s for o in owner) or s.startswith("该社")):
                linked.append(k)
    # Second pass has access to query and first retrieved passage only.
    first = hybrid[:1]
    expanded = (
        query
        + " "
        + (" ".join(blocks[k] for k in first))
        + " 仅限 不适用 更正 撤销 暂停 该社"
    )
    second = rank_for("GE-02", expanded, blocks, None)

    def priority(k):
        return int(bool(re.search(r"仅限|不适用|更正|撤销|暂停|^该社", blocks[k])))

    return {
        "full": keys,
        "chapter": chapter,
        "bge": dense,
        "hybrid": hybrid,
        "entity": list(dict.fromkeys(entity + linked + chapter)),
        "multi_retrieve": list(
            dict.fromkeys(first + sorted(second, key=priority, reverse=True))
        ),
    }


def evaluate(unit, lines, orders, proof):
    blocks = {f"T{i}": s for i, s in enumerate(lines)}
    for method in METHODS:
        for budget in BUDGETS:
            parts, used = packed(unit, blocks, orders[method], budget)
            flags = [int(any(x in t for _, t in parts)) for x in proof]
            yield {
                "method": method,
                "budget": budget,
                "used": used,
                "primary": flags[0],
                "dependency": flags[1],
                "complete": int(all(flags)),
                "partial": int(sum(flags) == 1),
            }


def run(output, model_root):
    provider, pin = model_provider(model_root)
    unit = Units(Tokenizer.from_file(str(provider.tokenizer_path)))
    panel = list(cases())
    strings = sorted(
        {s for _, _, _, q, lines, _ in panel for s in [q, *lines]},
        key=lambda s: (unit.count(s), s),
    )
    try:
        matrix = np.array(provider.embed_texts(strings))
    finally:
        provider.close()
    index = Cosine(dict(zip(strings, matrix, strict=True)))
    rows = []
    for length, position, kind, q, lines, proof in panel:
        text = "\n".join(lines)
        blocks = {f"T{i}": s for i, s in enumerate(lines)}
        orders = ordering(q, blocks, index)
        meta = {
            "bucket": length,
            "position": position,
            "kind": kind,
            "han": len(HAN.findall(text)),
            "chars": len(text),
            "tokens": unit.count(text),
            "source": hashlib.sha256(text.encode()).hexdigest(),
            "anchor_offset": text.index(proof[0]),
            "dependency_offset": text.index(proof[1]),
        }
        rows.extend(meta | r for r in evaluate(unit, lines, orders, proof))
    output.mkdir(parents=True, exist_ok=True)
    write(output / "long-observations.csv", rows)
    groups = defaultdict(list)
    for row in rows:
        groups[row["bucket"], row["method"], row["budget"]].append(row)
    write(
        output / "long-summary.csv",
        [
            {
                "bucket": key[0],
                "method": key[1],
                "budget": key[2],
                "n": len(g),
                **{
                    k: sum(r[k] for r in g)
                    for k in ("primary", "dependency", "complete", "partial")
                },
            }
            for key, g in groups.items()
        ],
    )
    result = {
        "panel": len(panel),
        "positions": len(rows),
        "methods": METHODS,
        "budgets": BUDGETS,
        "model": pin,
        "cpu_only": True,
        "generation_calls": 0,
        "scope": "synthetic controlled span retention, not semantic correctness",
        "vectors": len(strings),
    }
    save(output / "long-manifest.json", result)
    return result


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("output", type=Path)
    ap.add_argument("model_root", type=Path)
    args = ap.parse_args()
    print(json.dumps(run(args.output, args.model_root)))
