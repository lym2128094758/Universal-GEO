"""Freeze 120 synthetic Chinese GEO articles and their exact evidence labels."""

import argparse
import csv
import hashlib
import json
import re
from collections import Counter
from itertools import combinations
from pathlib import Path
from random import Random

ROOT = Path(__file__).resolve().parents[1]
SCENARIOS = ROOT / "research/corpus/build098-scenarios.tsv"
VERSION = "geo-six-industry-reference-1"
SEED = 104098
PHASES = {
    "train": ("实务导语", "办理顺序", "参数与比较", "观察备注"),
    "dev": ("边界先读", "决策分支", "有效读数", "办理条目"),
    "test": ("核验记录", "现场路径", "取证时段", "常见误判"),
}
OPENINGS = {
    "train": "准备办理的读者可沿下列顺序核对所需资料。",
    "dev": "先判断前提是否成立，再决定是否采用方案。",
    "test": "这份记录用于复查不同口径下的陈述及版本变化。",
}
# Supplemental procedures give the six long articles distinct subject matter.
SUPPLEMENTS = {
    "教育培训": (
        "任务评分",
        "同行观察",
        "场景材料",
        "课前问卷",
        "助教交班",
        "安全边界",
        "原始作业",
    ),
    "消费电子": (
        "固件回读",
        "隔离网络",
        "储存分组",
        "静音状态",
        "输入接口",
        "显示档位",
        "复位备件",
    ),
    "工业设备": (
        "工位铭牌",
        "隔离挂牌",
        "读数采集",
        "试件规格",
        "交班工具",
        "维修报告",
        "出厂点检",
    ),
    "企业软件": (
        "索引版本",
        "角色快照",
        "独立副本",
        "审计流水",
        "任务编排",
        "迁移账册",
        "回放权限",
    ),
    "生活服务": (
        "入场窗口",
        "等候顺序",
        "无障碍设施",
        "临时暂停",
        "便民名册",
        "场地核对",
        "闭馆记录",
    ),
    "旅游服务": (
        "换乘站牌",
        "防风路径",
        "替代讲解",
        "家庭停留",
        "人数清点",
        "临时预警",
        "返程通告",
    ),
}
CHECKS = (
    ("准备", "先标明查验人员和目标，再核对文档中的限定语。"),
    ("核对", "以当次登记单为起点寻找对照材料，记录可能缺失的项目。"),
    ("采样", "同时保存现场观察和文字说明，便于独立复核其对应关系。"),
    ("转交", "将本次处理区域、授权范围和可查阅的位置一起移交。"),
    ("变更", "收集适用范围变化的明确证据，避免假设旧材料仍然有效。"),
    ("询问", "用准确的原问题记录访客需求，同时分开处理涉及个人的信息。"),
    ("回读", "重新打开原始材料并检查行列位置，确认所取内容来源一致。"),
    ("复盘", "明确哪些结论只适用于当前条件，再记录可单独复验的现象。"),
    ("转派", "若当前岗位无法处理，应明确负责单位和待核实事项。"),
    ("暂停", "把无法验证的步骤标为待处理，同时保留实测和原始登记。"),
    ("审阅", "让第二位检查人按照不同顺序复查重要出处和异常项目。"),
    ("预演", "在隔离环境模拟同类场景，以便提前识别可能重现的故障。"),
    ("恢复", "核对上一个可确认的状态，确认现状满足前置要求后再恢复。"),
    ("结案", "把实际观察、未决问题和替代选择分别登记，留下后续回读入口。"),
    ("跨期", "核对两个时间段各自的适用规则，补充失效依据和生效条件。"),
    ("留存", "记录材料原件保存位置与授权，便于他人验证当次决策。"),
    ("替换", "有替代方案时复核其适用边界，并给当前读者能核对的依据。"),
    ("复验", "依相同输入重走一次流程，保留分歧和失败的实测回执。"),
)


def canonical(data):
    return json.dumps(
        data, ensure_ascii=False, sort_keys=True, separators=(",", ":")
    ).encode()


def sha(data):
    return hashlib.sha256(data).hexdigest()


def partition(i):
    return "train" if i <= 7 else "dev" if i <= 12 else "test"


def appendix(row, phases):
    topic, sector = row["topic"], row["industry"]
    lines = []
    for step, (stage, instructions) in enumerate(phases):
        lines.append(f"## {topic}的{stage}记录")
        axes = SUPPLEMENTS[sector]
        for position, axis in enumerate(axes):
            field = row["condition"] if position % 2 else row["audience"]
            issue = row["barrier"] if (step + position) % 2 else row["task"]
            lines.append(
                f"{axis}在{stage}阶段应留一份完整记录。{instructions}"
                f"{topic}的复核对象为{field}，仍须核实适用边界。"
                f"涉及{issue}时，记录经办人员确认的原始依据，并明确处理结果及下一次检查要求。"
                "同一材料出现不同解释时，应逐条列出适用场景，保存各次陈述和出处。"
                "缺失材料可以登记为待补，但不得据此填写未记录的数据。"
            )
    return "\n\n".join(lines)


def expanded_guide(row, part):
    topic, sector = row["topic"], row["industry"]
    records = []
    frames = {
        "train": ("材料整理", "岗位讲解", "课堂校验", "实践提示"),
        "test": ("登记异常", "对照材料", "失效回执", "复核窗口"),
    }[part]
    for frame in frames:
        records.append("## " + frame)
        for axis in SUPPLEMENTS[sector]:
            if part == "train":
                body = (
                    f"在{frame}练习中选择{axis}作为讨论对象。把{topic}的任务描述拆成"
                    f"可以观察的输入与结果，然后由{row['audience']}各自记录一条发现。"
                    f"练习围绕{row['task']}，讲解者说明{row['condition']}具体如何限制活动。"
                    "演练结束后交换自己的记录卡，比较几种描述为什么可能有不同含义。"
                    "整组只使用标明适用范围的资料。发现无法复述的说法时把出处页码记在表外。"
                )
            else:
                body = (
                    f"{topic}在{frame}的材料涉及{axis}。一次排查需要辨别当前说法从哪个"
                    f"环节写入，以及是否已核实{row['condition']}。若线索只剩文档标题，"
                    f"应回到{row['task']}的说明重新确认。{row['barrier']}仍被登记为相关限制。"
                    "如两份记录到达顺序不同，可以同时保留并登记观察点。最终回执需能指出"
                    "当次核对人员依据的版本与差异位置。"
                )
            records.append(body)
    return "\n\n".join(records)


def make_facts(row, random, ordinal):
    topic = row["topic"]
    condition = row["condition"]
    unit = row["unit"]
    value = random.randint(6, 92) if unit != "公里" else random.randint(2, 18)
    old = max(1, value - random.randint(2, 5))
    recent = 2026
    fact = {
        "definition": f"{topic}是一项用于{row['task']}的合成服务。",
        "audience": f"{topic}面向{row['audience']}。",
        "condition": f"{topic}的启用条件为{condition}。",
        "limit": f"使用{topic}时，{row['barrier']}。",
        "parameter": f"在{condition}的情况下，{topic}的{row['metric']}为{value}{unit}。",
        "contrast": f"若重点是{row['task']}，优先核对{topic}，而{row['contrast']}按另行公布的范围办理。",
        "date": f"{topic}的当前记录在{recent}年8月1日生效。",
        "routing": f"{topic}的办理入口只接受已核对启用条件的申请。",
        "approval": f"{topic}的当次受理仍需登记对象和现场前提。",
    }
    if ordinal in (5, 11, 17, 20):
        fact["historical"] = (
            f"旧台账在2025年曾记录{topic}的{row['metric']}为{old}{unit}，该口径已撤销。"
        )
    if ordinal in (6, 12, 18):
        fact["conflict"] = (
            f"同一条件的待审记录却把{topic}的{row['metric']}写为{value + 1}{unit}，两处存在矛盾。"
        )
    return fact


def render(row, fact, part, ordinal):
    topic = row["topic"]
    profile = (
        "long_manual"
        if ordinal == 20
        else (
            "short_card"
            if ordinal % 4 == 1
            else ("table_page" if ordinal % 4 == 2 else "standard_page")
        )
    )
    names = PHASES[part]
    title = "# " + topic + "\n\n"
    first = OPENINGS[part] + " 本文属于合成研究语料。"
    priorities = {
        "train": (
            "definition",
            "audience",
            "condition",
            "routing",
            "parameter",
            "contrast",
            "limit",
            "approval",
            "date",
        ),
        "dev": (
            "limit",
            "condition",
            "definition",
            "contrast",
            "audience",
            "parameter",
            "date",
            "routing",
            "approval",
        ),
        "test": (
            "contrast",
            "date",
            "approval",
            "definition",
            "parameter",
            "limit",
            "routing",
            "audience",
            "condition",
        ),
    }[part]
    if profile == "short_card":
        blocks = ["## " + names[0], first, "".join(fact[k] for k in priorities)]
    else:
        blocks = [first]
        for i, section in enumerate(names):
            take = priorities[i * 2 : (i + 1) * 2] if i < 3 else priorities[6:]
            blocks.extend(["## " + section, "\n\n".join(fact[k] for k in take)])
        if profile == "table_page":
            blocks.extend(
                [
                    "## 项目清单",
                    f"| 本页面事项 | 核对入口 |\n|---|---|\n| {row['task']} | 当次复核单 |\n| {row['contrast']} | 独立资料 |",
                    "## 留存",
                    f"| 留存内容 | 注意事项 |\n|---|---|\n| {row['metric']} | 记录工况 |\n| {row['condition']} | 核对有效期 |",
                ]
            )
    blocks.extend(fact[k] for k in ("historical", "conflict") if k in fact)
    if ordinal in (7, 14):
        profile = "extended_guide"
        blocks.append(expanded_guide(row, part))
    if profile == "long_manual":
        blocks.append(appendix(row, CHECKS))
    return title + "\n\n".join(blocks), f"{part}_{profile}", profile


def queries(row, facts, body):
    topic = row["topic"]
    values = [
        ("definition", f"{topic}是什么？", ("definition",)),
        (
            "comparison",
            f"{topic}和{row['contrast']}在办理范围上怎样区分？",
            ("contrast", "definition"),
        ),
        (
            "recommendation",
            f"需要{row['task']}，应该先核对哪个方案？",
            ("contrast", "condition"),
        ),
        (
            "parameter",
            f"{topic}的{row['metric']}是多少，在哪种条件下适用？",
            ("parameter", "condition"),
        ),
        ("audience", f"哪些人可以办理{topic}？", ("audience", "limit")),
        ("restriction", f"{topic}有哪些限制？", ("condition", "limit")),
        ("temporal", f"{topic}从何时采用当前记录？", ("date",)),
        (
            "multihop",
            f"我是{row['audience']}，满足什么现场条件才可申请{topic}？",
            ("audience", "condition", "routing", "approval", "limit"),
        ),
        ("unanswerable", f"{topic}的退款到账机构账号是哪一个？", ()),
    ]
    result = []
    for kind, question, keys in values:
        if kind == "temporal" and "historical" in facts:
            keys = (*keys, "historical")
        conflict = kind == "parameter" and "conflict" in facts
        if conflict:
            keys = (*keys, "conflict")
        evidence = []
        for key in keys:
            quote = facts[key]
            if body.count(quote) != 1:
                raise ValueError("ambiguous evidence anchor")
            start = body.index(quote)
            end = start + len(quote)
            evidence.append(
                {
                    "field": key,
                    "quote": quote,
                    "start": start,
                    "end": end,
                    "byte_start": len(body[:start].encode()),
                    "byte_end": len(body[:end].encode()),
                    "quote_sha256": sha(quote.encode()),
                }
            )
        result.append(
            {
                "intent": kind,
                "question": question,
                "label_source": "synthetic_reference",
                "answerability": "CONFLICT_REVIEW"
                if conflict
                else ("SOURCE" if keys else "UNANSWERABLE"),
                "required_evidence": evidence,
                "qualifier_fields": [
                    k
                    for k in keys
                    if k in ("condition", "limit", "date", "historical", "conflict")
                ],
                "forbidden": [
                    "未出现的实际费用",
                    "未授权的主体或条件",
                    "其他方案的参数",
                    "未写明的适用日期",
                ]
                + (["任选一个冲突量值作为事实"] if conflict else [])
                + (["编造退款账户"] if not keys else []),
            }
        )
    return result


def corpus():
    with SCENARIOS.open(encoding="utf8", newline="") as source:
        scenarios = list(csv.DictReader(source, delimiter="\t"))
    for row in scenarios:
        code = row["code"]
        ordinal = int(code[2:])
        part = partition(ordinal)
        facts = make_facts(row, Random(f"{SEED}:{code}"), ordinal)
        body, template, profile = render(row, facts, part, ordinal)
        yield {
            "article_id": code,
            "industry": row["industry"],
            "family": code,
            "template": template,
            "partition": part,
            "profile": profile,
            "topic": row["topic"],
            "article": body,
            "article_sha256": sha(body.encode()),
            "han_characters": len(re.findall(r"[一-鿿]", body)),
            "license": "project_owned_synthetic",
            "label_source": "synthetic_reference",
            "layout_controls": {
                "complete_compact_reference": ordinal in (9, 13),
                "historical_claim": "historical" in facts,
                "reported_conflict": "conflict" in facts,
                "multiple_tables": profile == "table_page",
            },
            "queries": queries(row, facts, body),
        }


def freeze():
    records = list(corpus())
    if len(records) != 120 or len({r["article_sha256"] for r in records}) != 120:
        raise ValueError("expected 120 independent scenario records")
    counts = Counter(r["industry"] for r in records)
    if len(counts) != 6 or any(n != 20 for n in counts.values()):
        raise ValueError("industry imbalance")
    templates = {
        p: sorted({r["template"] for r in records if r["partition"] == p})
        for p in PHASES
    }
    if len({t for group in templates.values() for t in group}) != sum(
        map(len, templates.values())
    ):
        raise ValueError("cross-partition template leakage")
    payload = b"".join(canonical(r) + b"\n" for r in records)
    grams = {}
    for record in records:
        han = re.sub(r"[^一-鿿]", "", record["article"])
        grams[record["article_id"]] = {han[i : i + 8] for i in range(len(han) - 7)}
    similarity, left, right = max(
        (len(grams[a] & grams[b]) / len(grams[a] | grams[b]), a, b)
        for a, b in combinations(grams, 2)
    )
    if similarity > 0.70:
        raise ValueError("near-duplicate synthetic articles")
    manifest = {
        "version": VERSION,
        "seed": SEED,
        "records": len(records),
        "record_sha256": sha(payload),
        "scenario_sha256": sha(SCENARIOS.read_text(encoding="utf8").encode()),
        "max_distinct_article_han_8gram_jaccard": round(similarity, 8),
        "max_similarity_pair": [left, right],
        "industry_counts": dict(counts),
        "partition_counts": dict(Counter(r["partition"] for r in records)),
        "profiles": dict(Counter(r["profile"] for r in records)),
        "templates_by_partition": templates,
        "queries": sum(len(r["queries"]) for r in records),
        "answerability": dict(
            Counter(q["answerability"] for r in records for q in r["queries"])
        ),
        "article_list": [
            {
                "article_id": r["article_id"],
                "article_sha256": r["article_sha256"],
                "partition": r["partition"],
                "han_characters": r["han_characters"],
            }
            for r in records
        ],
        "independent_human_gold": False,
    }
    return payload, manifest


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("directory", type=Path)
    out = cli.parse_args().directory
    out.mkdir(parents=True, exist_ok=True)
    payload, manifest = freeze()
    (out / "articles-build098.jsonl").write_bytes(payload)
    (out / "manifest-build098.json").write_bytes(
        json.dumps(manifest, ensure_ascii=False, indent=2).encode() + b"\n"
    )


if __name__ == "__main__":
    main()
