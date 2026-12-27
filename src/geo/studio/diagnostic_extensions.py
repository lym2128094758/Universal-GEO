"""Additional explainable issue cues, separate from the frozen feature manifest."""

import re
from collections import Counter

from geo.document_processing.knowledge_chunking import TOKENS

SPECS = {
    "UNBOUND_TITLE_TERMS": (
        "STRUCTURE",
        "STR_CORE_0011",
        ("OP_11B",),
        "SOURCE_SEMANTIC",
    ),
    "MIXED_DISCOURSE_MARKERS": (
        "STRUCTURE",
        "STR_CORE_0010",
        ("OP_10A",),
        "SOURCE_SEMANTIC",
    ),
    "SUMMARY_REPEATS_LEAD": (
        "STRUCTURE",
        "STR_CORE_0002",
        ("OP_02B",),
        "SOURCE_SEMANTIC",
    ),
    "POTENTIAL_BARE_MEASURE": (
        "EVIDENCE",
        "STR_CORE_0006",
        ("OP_06A",),
        "FACT_REQUEST",
    ),
    "UNRESOLVED_DEFINITION_QUERY": (
        "QUERY",
        "STR_CORE_0005",
        ("OP_05A",),
        "FACT_REQUEST",
    ),
    "POTENTIAL_OFFICIAL_SCOPE": (
        "EVIDENCE",
        "STR_CORE_0014",
        ("OP_14C",),
        "FACT_REQUEST",
    ),
    "DISTANT_SOURCE_MARKER": (
        "EVIDENCE",
        "STR_CORE_0008",
        ("OP_08A",),
        "AUTHORIZED_ENHANCEMENT",
    ),
    "MIXED_TEMPORAL_LANGUAGE": (
        "EVIDENCE",
        "STR_CORE_0007",
        ("OP_07B",),
        "FACT_REQUEST",
    ),
    "PROBABLE_PREFIX_BUDGET_CUT": (
        "RETRIEVABILITY",
        "STR_CORE_0002",
        ("OP_02B",),
        "SOURCE_SEMANTIC",
    ),
}
FACT_TYPES = {
    "POTENTIAL_BARE_MEASURE": "numeric_spec",
    "UNRESOLVED_DEFINITION_QUERY": "official_definition",
    "POTENTIAL_OFFICIAL_SCOPE": "boundary_spec",
    "DISTANT_SOURCE_MARKER": "source_citation",
    "MIXED_TEMPORAL_LANGUAGE": "temporal_metadata",
}
SUMMARY = re.compile(r"^\s*(?:摘要|要点|内容提要)[：:]\s*(\S.{15,})")
MEASURE = re.compile(
    r"(?:温度|功率|价格|时长|容量|额定电压).{0,5}?(?:为|是|达到)[ \t]*[+-]?\d+(?:\.\d+)?(?=[，。；]|$)"
)
DISCOURSE = {
    "condition": r"仅限|只适用|除非|例外",
    "process": r"第一步|下一步|最后一步",
    "price": r"价格为|收费为",
    "history": r"最初|后来|曾经",
}
TECH = re.compile(r"`([A-Za-z][A-Za-z0-9_-]{2,})`")
DATE = re.compile(r"(?:19|20)\d{2}年")
SOURCE = re.compile(r"(?m)^(?:来源|参考资料|参考来源)[：:]")
SCOPE = re.compile(r"以.{1,25}(?:为准|为依据)|官方解释|正式通知")
DEFINITION = re.compile(r"是一种|是指|定义为|指的是")


def additional_cues(text, blocks, paragraphs, queries, emit):
    normalized = Counter(row["normalized_text"].strip() for row in paragraphs)
    standalone_source = [
        row["source_start"]
        for row in paragraphs
        if SOURCE.match(row["normalized_text"])
    ]
    for row in blocks:
        body = text[row["source_start"] : row["source_end"]]
        if row["heading_level"]:
            focus = TECH.findall(body)
            following = text[row["source_end"] : row["source_end"] + 600]
            if (
                focus
                and following.strip()
                and not any(key in following for key in focus)
            ):
                emit(
                    "UNBOUND_TITLE_TERMS",
                    row,
                    [],
                    "标题里的代码名称在下方固定窗口未复现",
                    "LOW",
                )
            continue
        if (
            len(body) > 110
            and sum(bool(re.search(pattern, body)) for pattern in DISCOURSE.values())
            >= 3
        ):
            emit(
                "MIXED_DISCOURSE_MARKERS",
                row,
                [],
                "段内发现至少三类主题标志，需确认是否适合拆分",
                "LOW",
            )
        if (m := SUMMARY.match(body)) and normalized[m[1].strip()]:
            emit(
                "SUMMARY_REPEATS_LEAD",
                row,
                [],
                "摘要正文与独立正文段落逐字相同",
                "HIGH",
            )
        if MEASURE.search(body):
            emit(
                "POTENTIAL_BARE_MEASURE",
                row,
                [],
                "识别到参数数值和句末，未定位紧随单位",
            )
        if SCOPE.search(body):
            emit(
                "POTENTIAL_OFFICIAL_SCOPE",
                row,
                [],
                "原文出现强制来源或范围表述，编辑前需要正式依据",
            )
        if DATE.search(body) and re.search(r"当前|现在|现行|目前|仍然", body):
            emit(
                "MIXED_TEMPORAL_LANGUAGE",
                row,
                [],
                "段内年份与当前状态措辞共现，时效归属待核实",
                "LOW",
            )
        if (
            standalone_source
            and MEASURE.search(body)
            and any(a - row["source_end"] > 300 for a in standalone_source)
        ):
            emit(
                "DISTANT_SOURCE_MARKER",
                row,
                [],
                "较远处存在来源标记，归属尚未绑定",
                "LOW",
            )
    if not paragraphs:
        return
    for row in queries:
        query = row["query"]
        if "DEFINITION" in row["intent_markers"] and not DEFINITION.search(text):
            emit(
                "UNRESOLVED_DEFINITION_QUERY",
                paragraphs[0],
                [query],
                "定义查询未命中显式定义构式",
                "LOW",
            )
        terms = {word for word in re.findall(r"[A-Za-z][A-Za-z0-9_-]{3,}", query)}
        prefix_marks = list(TOKENS.finditer(text[:1800]))[:256]
        if len(prefix_marks) == 256 and terms:
            cutoff = prefix_marks[-1].end()
            if not any(key in text[:cutoff] for key in terms):
                after = next(
                    (
                        b
                        for b in paragraphs
                        if b["source_start"] >= cutoff
                        and any(key in b["normalized_text"] for key in terms)
                    ),
                    None,
                )
                if after:
                    emit(
                        "PROBABLE_PREFIX_BUDGET_CUT",
                        after,
                        [query],
                        "查询技术词落在 256 个本机词法标记以上",
                        "MEDIUM",
                    )
