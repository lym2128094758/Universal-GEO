"""Closed-source Mock templates. Every variant is reproducible from the bound paragraph."""

import re
from dataclasses import dataclass
from difflib import SequenceMatcher

LEGACY_POLICY = "source-semantic-r4a-v1"
POLICY = "source-semantic-r4a-r1-v2"
PROFILES = {LEGACY_POLICY: "1.0.0", POLICY: "1.1.0"}
BOUNDARY_LABEL = "原文适用边界："
SAFE_TEXT = re.compile(r"[\r\n<>`\[\]#|*_\\\x00-\x1f]")
SENTENCES = re.compile(r"[^。！？]+[。！？]")


@dataclass(frozen=True)
class Template:
    operation_id: str
    instruction: str


TEMPLATES = {
    "STR_CORE_0001": Template(
        "ISO_SEMANTIC_0001", "将原声明中的明确结论完整摘录到该段开头。"
    ),
    "STR_CORE_0002": Template(
        "ISO_SEMANTIC_0002", "从该段提取完整句作为原文摘录，保留段落原始陈述。"
    ),
    "STR_CORE_0003": Template(
        "ISO_SEMANTIC_0003", "整理原文已有问答的边界，保留原问题和完整原回答。"
    ),
    "STR_CORE_0010": Template(
        "ISO_SEMANTIC_0010", "在同段显式主体绑定唯一时，以同一主体补全裸指代。"
    ),
    "STR_CORE_0014": Template(
        "ISO_SEMANTIC_0014", "为已明确陈述的适用边界标注原文归属，保留所有限定。"
    ),
}
BY_OPERATION = {template.operation_id: key for key, template in TEMPLATES.items()}


def instruction(strategy: str, policy: str) -> str:
    if strategy == "STR_CORE_0001" and policy == POLICY:
        return "将唯一独立结论原句移至段首，同一句只保留一次。"
    return TEMPLATES[strategy].instruction


def variants(strategy: str, body: str, policy: str = POLICY) -> tuple[str, ...]:
    if len(body) > 4096 or SAFE_TEXT.search(body) or body.strip() != body:
        return ()
    if re.match(r"^(?:[-+] |\d+[.)] |>|原文|摘录|摘要|要点)", body):
        return ()
    if strategy == "STR_CORE_0003":
        pair = re.fullmatch(
            r"(问[：:][^？?]{5,160}[？?])((?:答|回答)[：:].{8,360}[。！])", body
        )
        return (f"{pair[1]} {pair[2]}",) if pair else ()
    if strategy == "STR_CORE_0010":
        pair = re.fullmatch(
            r"(服务主体[：:]([\w]{2,24})。)该主体([^。]{6,180}。)", body
        )
        if not pair or re.search(r"以及|或者|和|与|及|或", pair[2]):
            return ()
        return (f"{pair[1]}{pair[2]}{pair[3]}",)
    if strategy == "STR_CORE_0014":
        if re.fullmatch(r"(?:仅适用于|只适用于|适用条件[：:])[^。]{12,180}。", body):
            return (BOUNDARY_LABEL + body,)
        return ()
    sentences = tuple(SENTENCES.findall(body))
    if len(sentences) < 2 or "".join(sentences) != body:
        return ()
    if policy not in PROFILES:
        return ()
    if strategy == "STR_CORE_0001" and policy == POLICY:
        conclusions = [i for i, s in enumerate(sentences) if re.match(r"^结论[：:]", s)]
        if (
            len(conclusions) != 1
            or conclusions[0] == 0
            or re.search(
                r"如上|上述|此前|下文|如下|据此|因此|由此|综上|该|其|这|它|依据|据介绍|表示|称|引述|来源",
                body,
            )
        ):
            return ()
        index = conclusions[0]
        moved = sentences[index] + "".join(sentences[:index] + sentences[index + 1 :])
        return (moved,) if moved != body else ()
    if strategy == "STR_CORE_0001":
        conclusions = [s for s in sentences[1:] if re.match(r"^结论[：:]", s)]
        return (
            ("原文结论摘录：" + conclusions[0] + " " + body,)
            if len(conclusions) == 1
            else ()
        )
    if strategy == "STR_CORE_0002" and policy == LEGACY_POLICY and len(body) >= 75:
        return tuple(
            "原文摘录：" + s + " " + body for s in sentences if 16 <= len(s) <= 90
        )
    return ()


def overlap(query: str, body: str) -> int:
    words = re.findall(r"[\w]+", query.casefold())
    terms = {word[i : i + 2] for word in words for i in range(len(word) - 1)}
    return sum(term in body.casefold() for term in terms)


def evidence_spans(
    strategy: str, before: str, after: str, policy: str = POLICY
) -> list[dict]:
    """Byte positions relative to the bound block for original text in the output."""
    if after not in variants(strategy, before, policy):
        return []
    if strategy == "STR_CORE_0001" and policy == POLICY:
        source = list(SENTENCES.finditer(before))
        target = list(SENTENCES.finditer(after))
        ordered = sorted(
            source, key=lambda match: not match[0].startswith(("结论：", "结论:"))
        )
        return [
            {
                "source_byte_start": len(before[: a.start()].encode()),
                "source_byte_end": len(before[: a.end()].encode()),
                "candidate_byte_start": len(after[: b.start()].encode()),
                "candidate_byte_end": len(after[: b.end()].encode()),
            }
            for a, b in zip(ordered, target, strict=True)
        ]
    mapping = SequenceMatcher(None, before, after, autojunk=False).get_matching_blocks()
    spans = [
        {
            "source_byte_start": len(before[:i].encode()),
            "source_byte_end": len(before[: i + n].encode()),
            "candidate_byte_start": len(after[:j].encode()),
            "candidate_byte_end": len(after[: j + n].encode()),
        }
        for i, j, n in mapping
        if n
    ]
    if strategy == "STR_CORE_0010":
        label = before[:5]
        subject = before[len(label) : before.index("。")]
        subject_start = len(label.encode())
        ref_start = len(before.split("。", 1)[0].encode()) + len("。".encode())
        spans.append(
            {
                "source_byte_start": subject_start,
                "source_byte_end": subject_start + len(subject.encode()),
                "candidate_byte_start": ref_start,
                "candidate_byte_end": ref_start + len(subject.encode()),
            }
        )
    if policy == LEGACY_POLICY and strategy in {"STR_CORE_0001", "STR_CORE_0002"}:
        prefix = "原文结论摘录：" if strategy.endswith("0001") else "原文摘录："
        excerpt = after[len(prefix) : -(len(before) + 1)]
        index = before.index(excerpt)
        spans = [
            {
                "source_byte_start": len(before[:index].encode()),
                "source_byte_end": len(before[: index + len(excerpt)].encode()),
                "candidate_byte_start": len(prefix.encode()),
                "candidate_byte_end": len((prefix + excerpt).encode()),
            },
            {
                "source_byte_start": 0,
                "source_byte_end": len(before.encode()),
                "candidate_byte_start": len((prefix + excerpt + " ").encode()),
                "candidate_byte_end": len(after.encode()),
            },
        ]
    return spans
