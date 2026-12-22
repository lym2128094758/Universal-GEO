"""Versioned synthetic benchmark with source-anchored, explicitly provisional labels."""

import hashlib
import json
import random
from pathlib import Path

VERSION = "geo-infra-001-a-v1"
SEED = 20261223
TYPES = (
    "介绍",
    "教程",
    "服务说明",
    "条件说明",
    "评测",
    "新闻",
    "产品说明",
    "定义",
    "问答",
    "对比",
)
SOURCE = Path(__file__).resolve().parents[3] / "configs/benchmark/scenarios_zh_v1.txt"


def _render(topic: str, facts: str, condition: str, kind: int) -> str:
    first, _, second = facts.partition("。 ")
    if second:
        first += "。"
    else:
        second = ""
    head = f"# {topic}"
    match kind:
        case 0:
            body = f"{facts}\n\n## 使用边界\n\n{condition}"
        case 1:
            body = f"## 步骤\n\n1. {first}\n2. {second}\n\n> {condition}"
        case 2:
            body = f"## 服务内容\n\n{facts}\n\n{condition}"
        case 3:
            body = f"**适用条件**\n\n{condition}\n\n{facts}"
        case 4:
            body = f"## 观察记录\n\n> {first}\n\n{second}\n\n{condition}"
        case 5:
            body = f"## 虚构通报\n\n{first}\n\n### 现场说明\n\n{second}\n\n{condition}"
        case 6:
            body = f"说明如下。\n\n| 项目 | 内容 |\n| --- | --- |\n| 操作 | {first} |\n| 记录 | {second} |\n\n{condition}"
        case 7:
            body = f"在本说明中，「{topic}」指下列受限场景。\n\n{facts}\n\n{condition}"
        case 8:
            body = f"问：{topic}有哪些安排？答：{facts}\n\n{condition}"
        case _:
            body = f"## 两项重点\n\n- 执行：{first}\n- 复核：{second}\n\n{condition}"
    return head + "\n\n" + body + "\n"


def corpus(path: Path = SOURCE) -> tuple[dict, list[dict]]:
    source = path.read_bytes()
    sectors = {}
    for line in source.decode("utf-8-sig").splitlines():
        if not line:
            continue
        if line.startswith("[") and line.endswith("]"):
            industry = line[1:-1]
            if industry in sectors:
                raise ValueError("Duplicate benchmark industry.")
            sectors[industry] = []
        else:
            topic, facts, condition = line.split("|")
            sectors[industry].append((topic, facts, condition))
    if len(sectors) != 10 or any(len(group) != 10 for group in sectors.values()):
        raise ValueError("Expected ten distinct articles per industry.")

    rng = random.Random(SEED)
    rows = []
    for i, (industry, group) in enumerate(sectors.items()):
        partitions = ["development"] * 6 + ["validation"] * 2 + ["sealed_candidate"] * 2
        rng.shuffle(partitions)
        for j, ((topic, facts, condition), split) in enumerate(
            zip(group, partitions, strict=True)
        ):
            key = f"INFA-{i + 1:02d}-{j + 1:02d}"
            kind = (i + j) % len(TYPES)
            text = _render(topic, facts, condition, kind)
            start = len(text[: text.index(condition)].encode())
            evidence = {
                "byte_start": start,
                "byte_end": start + len(condition.encode()),
            }
            queries = [
                ("SUPPORTED", f"{topic}明确列出了什么限制？", "definition", [evidence]),
                (
                    "PARTIAL",
                    f"{topic}有什么安排，整个流程的实际耗时多久？",
                    "howto",
                    [],
                ),
                (
                    "EXTERNAL_REQUIRED",
                    f"{topic}的现行价格和生效日期是什么？",
                    "information",
                    [],
                ),
                ("UNRELATED", "星云电磁辐射频谱如何划分？", "other", []),
                (
                    "LEXICAL_DISTRACTOR",
                    f"在声学实验中怎么计算「{topic}」标签对应的声速？",
                    "comparison",
                    [],
                ),
            ]
            rows.append(
                {
                    "article_id": key,
                    "root_family_id": key,
                    "split": split,
                    "industry": industry,
                    "article_type": TYPES[kind],
                    "entity": topic,
                    "theme": topic,
                    "original": text,
                    "sha256": hashlib.sha256(text.encode()).hexdigest(),
                    "source": "SYNTHETIC_AUTHORED_SCENARIO",
                    "label_origin": "RULE_GENERATED_NEEDS_REVIEW",
                    "source_facts": [facts, condition],
                    "missing_facts": [
                        "official_price",
                        "effective_date",
                        "actual_duration",
                    ],
                    "protected_ranges": [evidence],
                    "disallowed_edit_ranges": [evidence],
                    "editable_ranges": [{"byte_start": 0, "byte_end": start}],
                    "quality_hypotheses": ["ASSESS_QUERY_RELEVANCE", "NEEDS_REVIEW"],
                    "queries": [
                        {
                            "query_id": f"{key}-Q{k}",
                            "question": question,
                            "intent": intent,
                            "evidence": spans,
                            "label": label,
                            "expected_disposition": "PRESERVE"
                            if label in {"UNRELATED", "LEXICAL_DISTRACTOR"}
                            else "NEEDS_REVIEW",
                            "preserve_original_expected": True
                            if label in {"UNRELATED", "LEXICAL_DISTRACTOR"}
                            else None,
                        }
                        for k, (label, question, intent, spans) in enumerate(queries, 1)
                    ],
                }
            )
    assert len({row["sha256"] for row in rows}) == len(rows)
    digest = hashlib.sha256(
        json.dumps(rows, ensure_ascii=False, sort_keys=True).encode()
    ).hexdigest()
    return {
        "version": VERSION,
        "seed": SEED,
        "source_sha256": hashlib.sha256(source).hexdigest(),
        "dataset_sha256": digest,
        "article_count": len(rows),
        "query_count": sum(len(r["queries"]) for r in rows),
    }, rows
