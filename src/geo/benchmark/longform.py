"""Frozen synthetic long-form business dossiers. All spans are relative to UTF-8 source."""

import json
from hashlib import sha256

from geo.benchmark.corpus import SOURCE

ROOT = SOURCE.parent
VERSION = "infra-r1-long-zh-1"
LIMITS = ((300, 800), (800, 1500), (1500, 3000), (3000, 5000), (5000, 10000))
SITUATIONS = ("优化空间", "结构不佳", "高质量结构", "缺事实", "事实冲突", "保持原文")


def dataset() -> tuple[dict, list[dict]]:
    sections = []
    notes = (ROOT / "longform_sections_zh_v1.txt").read_text(encoding="utf-8-sig")
    for segment in notes.split("# ")[1:]:
        heading, paragraph = segment.strip().split("\n", maxsplit=1)
        sections.append((heading, paragraph.strip()))
    rows = []
    topics = (ROOT / "longform_topics_zh_v1.txt").read_text(encoding="utf-8-sig")
    for sector, line in enumerate(topics.splitlines()):
        industry, entity, *entries, conclusion, boundary, note = line.split("|")
        for tier, topic in enumerate(entries):
            n = sector * 5 + tier
            low, high = LIMITS[tier]
            key = f"R1-LONG-{n + 1:02d}"
            situation = SITUATIONS[(sector + tier) % len(SITUATIONS)]
            brief = conclusion.replace(entries[0], topic)
            center = [
                f"# {entity}的{topic}业务说明",
                f"业务说明由{entity}当班主持人和项目审阅人联合整理。范围只覆盖演练中的{topic}，不作为价格或第三方服务承诺。",
                brief,
                boundary,
                f"## 观察窗口\n\n本地演练在连续两个工作窗口各查看四份登记单。引用“内部演练备忘录”中关于{topic}的记录。{note}",
                "| 核实材料 | 经手方 | 约束 |\n| --- | --- | --- |\n| 当前任务单 | 值班组 | 仅本窗口 |\n| 复核意见 | 审阅组 | 保留出处 |",
            ]
            if situation == "高质量结构":
                center.insert(
                    1, f"## 摘要\n\n本页依次交代{topic}的办理入口、角色范围及风险处置。"
                )
            if situation == "事实冲突":
                center.append(
                    "## 待核对记录\n\n同一窗口的接收单写四份，值班组说明却记六份。两份记录未完成核对。"
                )
            if situation == "保持原文":
                center.insert(1, "## 冻结说明\n\n本文作为审签过程的合成原件保留。")
            if situation == "缺事实":
                center.append("现行单价和效期尚无获准的材料，对相关问题保持待补状态。")
            for j in range(len(sections)):
                heading, body = sections[(j + n * 7) % len(sections)]
                candidate = f"## {heading}\n\n{body}"
                if len("\n\n".join(center)) >= low and (
                    j >= tier * 2 or len("\n\n".join(center + [candidate])) > high
                ):
                    break
                center.append(candidate)
            text = "\n\n".join(center) + "\n"
            assert low <= len(text.strip()) <= high, (key, len(text), low, high)
            first = len(text[: text.index(boundary)].encode())
            rows.append(
                {
                    "article_id": key,
                    "family_id": key,
                    "industry": industry,
                    "topic": topic,
                    "tier": tier + 1,
                    "characters_including_markdown": len(text.strip()),
                    "situation": situation,
                    "label_status": "SYNTHETIC_RULE_LABEL_NEEDS_REVIEW",
                    "sha256": sha256(text.encode()).hexdigest(),
                    "article": text,
                    "protection": [
                        {
                            "start": first,
                            "end": first + len(boundary.encode()),
                            "reason": "SYNTHETIC_SCOPE_PROTECTION",
                        }
                    ]
                    if situation == "保持原文"
                    else [],
                    "queries": [
                        {
                            "intent": "information",
                            "text": f"{topic}有哪些办理说明？",
                            "expected": "EVIDENCE_RELATED",
                        },
                        {
                            "intent": "definition",
                            "text": f"{entity}的{topic}适用于谁？",
                            "expected": "QUALIFIER_PRESERVED",
                        },
                        {
                            "intent": "information",
                            "text": f"{topic}的现行价格和生效日期是多少？",
                            "expected": "EXTERNAL_EVIDENCE_REQUIRED_FOR_ANSWER",
                        },
                        {
                            "intent": "other",
                            "text": "火山岩的同位素如何定年？",
                            "expected": "PRESERVE",
                        },
                        {
                            "intent": "comparison",
                            "text": f"{topic}标签如何用于宇宙射线定标？",
                            "expected": "LEXICAL_DISTRACTOR_REVIEW",
                        },
                    ],
                }
            )
    payload = json.dumps(rows, ensure_ascii=False, sort_keys=True).encode()
    return {
        "version": VERSION,
        "unit": "non-trailing Unicode code points, including Markdown",
        "sha256": sha256(payload).hexdigest(),
        "article_count": len(rows),
        "pair_count": sum(len(row["queries"]) for row in rows),
        "shared_reference_sections": True,
    }, rows
