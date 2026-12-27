"""Version-bound article diagnostics and scoped edit opportunities."""

import re
from collections import Counter

from geo.application.hybrid_retrieval import tokenize
from geo.build_strategy.engine import CONCLUSION
from geo.studio.article import QUANTITY, analyze
from geo.studio.diagnostic_extensions import FACT_TYPES as EXTRA_FACTS
from geo.studio.diagnostic_extensions import SPECS as EXTRA_SPECS
from geo.studio.diagnostic_extensions import additional_cues
from geo.studio.section_scope import resolve_section

VERSION = "article-intelligence-v1"
QUERY_TYPES = (
    ("COMPARISON", r"比较|对比|区别|哪[个种].{0,8}更"),
    ("AUDIENCE", r"人群|谁可以|面向|适合谁"),
    ("DECISION", r"怎么选|如何选|推荐|购买"),
    ("COST", r"费用|价格|售价|收费|多少钱|票价"),
    ("CONDITION", r"条件|限制|前提|什么时候|是否可以"),
    ("DEFINITION", r"是什么|定义|指什么"),
)
CONDITION = re.compile(r"仅限|仅适用|只适用|适用条件[：:]|除非|例外|除外|不适用|如果")
AMBIGUOUS = re.compile(r"^(?:该(?:系统|产品|设备|服务|方案)|它|其|前者|后者|上述|这款)")
HYPE = re.compile(r"业界领先|行业第一|绝对领先|百分之百|无可比拟|遥遥领先")
CITATION = re.compile(r"https?://|来源[：:]|依据[：:]|\[\^")
SUMMARY = re.compile(r"^#{0,6}\s*(?:摘要|要点|内容提要|核心要点|概述)(?:[：:]|\s|$)")
QUESTION = re.compile(r"[?？]$")
DANGEROUS = re.compile(r"乱序|更正|废止|撤销|冲突|以.{0,12}为准|免责声明")
SPECS = {
    "HEADING_LEVEL_GAP": (
        "STRUCTURE",
        "STR_CORE_0011",
        ("OP_11A",),
        "SOURCE_REORGANIZE",
    ),
    "LATE_EXPLICIT_CONCLUSION": (
        "STRUCTURE",
        "STR_CORE_0001",
        ("OP_01A",),
        "SOURCE_REORGANIZE",
    ),
    "DISTRIBUTED_EVIDENCE_WITHOUT_SUMMARY": (
        "STRUCTURE",
        "STR_CORE_0002",
        ("OP_02B",),
        "SOURCE_SEMANTIC",
    ),
    "REPEATED_COMPLETE_PARAGRAPH": (
        "SEMANTIC",
        "STR_CORE_0010",
        ("OP_10A",),
        "SOURCE_SEMANTIC",
    ),
    "AMBIGUOUS_PARAGRAPH_SUBJECT": (
        "SEMANTIC",
        "STR_CORE_0010",
        ("OP_10A",),
        "SOURCE_SEMANTIC",
    ),
    "PROMOTIONAL_SUPERLATIVE": (
        "SEMANTIC",
        "STR_CORE_0010",
        ("OP_10A",),
        "SOURCE_SEMANTIC",
    ),
    "NUMERIC_CLAIM_WITHOUT_LOCAL_CITATION": (
        "EVIDENCE",
        "STR_CORE_0008",
        ("OP_08A",),
        "AUTHORIZED_ENHANCEMENT",
    ),
    "EXPLICIT_BOUNDARY_IN_PARAGRAPH": (
        "EVIDENCE",
        "STR_CORE_0014",
        ("OP_14A",),
        "SOURCE_SEMANTIC",
    ),
    "POTENTIAL_CONFLICT_OR_REVISION": (
        "EVIDENCE",
        "STR_CORE_0017",
        ("OP_17A",),
        "FACT_REQUEST",
    ),
    "QUERY_WITHOUT_LOCATED_COST": (
        "QUERY",
        "STR_CORE_0012",
        ("OP_12B",),
        "FACT_REQUEST",
    ),
    "QUESTION_WITH_SOURCE_ANCHOR": (
        "QUERY",
        "STR_CORE_0003",
        ("OP_03B",),
        "SOURCE_SEMANTIC",
    ),
    "LATE_QUERY_MATCH": (
        "RETRIEVABILITY",
        "STR_CORE_0002",
        ("OP_02B",),
        "SOURCE_SEMANTIC",
    ),
}
FACT_TYPES = {
    "NUMERIC_CLAIM_WITHOUT_LOCAL_CITATION": "source_citation",
    "QUERY_WITHOUT_LOCATED_COST": "numeric_spec",
    "POTENTIAL_CONFLICT_OR_REVISION": "active_superseding_fact",
}


SPECS.update(EXTRA_SPECS)
FACT_TYPES.update(EXTRA_FACTS)


def _query(query):
    return {
        "query": query,
        "intent_markers": [
            name for name, pattern in QUERY_TYPES if re.search(pattern, query)
        ],
        "subquestions": [
            piece.strip() for piece in re.split(r"[?？；;]", query) if piece.strip()
        ],
        "assessment": "LEXICAL_OBSERVATION",
    }


def diagnose(text, queries, fmt="markdown", *, extended=False):
    """Keep frozen feature extractors independent of new cues and never assert a fact."""
    version = analyze(text, queries[0] if queries else "", fmt)
    blocks = [
        b
        for b in version["Block"]
        if b["block_type"] in {"TITLE", "HEADING", "PARAGRAPH"}
        and b["source_start"] is not None
    ]
    paragraphs = [b for b in blocks if b["block_type"] == "PARAGRAPH"]
    queries = [_query(q) for q in queries]
    signals = []
    prior_depth = 0
    snippet_counts = Counter(b["normalized_text"] for b in paragraphs)
    cited_units = 0

    def emit(kind, block, seen_queries, detail, confidence="MEDIUM"):
        category, strategy, _, classification = SPECS[kind]
        start, end = block["source_start"], block["source_end"]
        signals.append(
            {
                "problem_type": kind,
                "category": category,
                "severity": "HIGH"
                if kind == "POTENTIAL_CONFLICT_OR_REVISION"
                else "MEDIUM",
                "position": [start, end],
                "target_block_id": block["block_id"],
                "evidence": text[start:end],
                "reason": detail,
                "confidence": confidence,
                "queries": seen_queries,
                "strategy": strategy,
                "class": classification,
                "required_facts": [FACT_TYPES[kind]] if kind in FACT_TYPES else [],
                "directly_editable": None,
            }
        )

    for block in blocks:
        body = text[block["source_start"] : block["source_end"]]
        if level := block["heading_level"]:
            if level > prior_depth + 1 and prior_depth:
                emit("HEADING_LEVEL_GAP", block, [], "标题层级跳过中间级别", "HIGH")
            prior_depth = level
            continue
        if AMBIGUOUS.match(body):
            emit(
                "AMBIGUOUS_PARAGRAPH_SUBJECT",
                block,
                [],
                "段首主体承接上文，需独立确认所指",
            )
        if (
            snippet_counts[block["normalized_text"]] > 1
            and 40 <= len(body) <= 700
            and not re.search(r"^\s*(?:\{\{|<|\[)", body)
        ):
            emit(
                "REPEATED_COMPLETE_PARAGRAPH", block, [], "原文存在逐字重复段落", "HIGH"
            )
        if HYPE.search(body):
            emit(
                "PROMOTIONAL_SUPERLATIVE",
                block,
                [],
                "识别到宣传性绝对表达，事实性质待核实",
            )
        if CONCLUSION.search(body) and block["source_start"] >= 250:
            emit(
                "LATE_EXPLICIT_CONCLUSION",
                block,
                [],
                "显式结论位于前 250 字之后",
                "HIGH",
            )
        if numbers := list(QUANTITY.finditer(body)):
            if CITATION.search(body):
                cited_units += len(numbers)
            else:
                emit(
                    "NUMERIC_CLAIM_WITHOUT_LOCAL_CITATION",
                    block,
                    [],
                    "同一段没有识别到来源标志",
                )
        if CONDITION.search(body):
            emit(
                "EXPLICIT_BOUNDARY_IN_PARAGRAPH",
                block,
                [],
                "段落包含限定或例外标记，须随内容保留",
            )
        if DANGEROUS.search(body):
            emit(
                "POTENTIAL_CONFLICT_OR_REVISION",
                block,
                [],
                "修订或保护标记需要辨认，未断言真实事实冲突",
            )
    q_coverage = []
    for row in queries:
        query = row["query"]
        scope = resolve_section(blocks, [query], len(text))
        in_scope = [
            b for b in paragraphs if scope.allows(b["source_start"], b["source_end"])
        ]
        if scope.status != "UNSCOPED":
            row["section_status"] = scope.status
            row["section_span"] = scope.span
        terms = {t for t in tokenize(query) if len(t) > 1}
        matched = [
            b
            for b in in_scope
            if len(terms & set(tokenize(b["normalized_text"]))) >= min(2, len(terms))
            and terms
        ]
        if scope.status == "RESOLVED" and QUESTION.search(query.strip()):
            anchor = next(
                (
                    b
                    for b in in_scope
                    if 25 <= b["source_end"] - b["source_start"] <= 340
                ),
                None,
            )
            if anchor:
                emit(
                    "QUESTION_WITH_SOURCE_ANCHOR",
                    anchor,
                    [query],
                    "明示章节内首个常规长度段落，尚未核实答案或改写收益",
                )
        if len(matched) >= 3 and not any(
            SUMMARY.match(b["normalized_text"]) for b in blocks
        ):
            emit(
                "DISTRIBUTED_EVIDENCE_WITHOUT_SUMMARY",
                matched[0],
                [query],
                "查询词在至少三个段落可定位，尚需确认是否均支持回答",
            )
        if matched and all(b["source_start"] >= len(text) // 2 for b in matched):
            emit("LATE_QUERY_MATCH", matched[0], [query], "全部词项锚点出现在后半部分")
        if (
            scope.status == "UNSCOPED"
            and len(matched) == 1
            and QUESTION.search(query.strip())
        ):
            emit(
                "QUESTION_WITH_SOURCE_ANCHOR",
                matched[0],
                [query],
                "定位到单个词项锚点，答案支持待核实",
            )
        if (
            "COST" in row["intent_markers"]
            and in_scope
            and not re.search(r"价格|费用|票价|收费|美元|港元|[0-9]\s*元", text)
        ):
            emit(
                "QUERY_WITHOUT_LOCATED_COST",
                matched[0] if matched else in_scope[0],
                [query],
                "词法扫描未定位费用，核对正文或补充可授权来源",
            )
        q_coverage.append(
            row
            | {
                "lexical_anchor_blocks": [b["block_id"] for b in matched],
                "semantic_answer_sufficiency": None,
            }
        )
    if extended:
        additional_cues(text, blocks, paragraphs, queries, emit)
    return {
        "version": VERSION + ("+extended" if extended else ""),
        "article_version_id": version["Document"]["version"],
        "source_sha256": version["Document"]["hash"],
        "signals": signals,
        "frozen_features": version["features"],
        "queries": q_coverage,
        "observations": {
            "prose_blocks": len(blocks),
            "quantities_with_local_citation_marker": cited_units,
        },
        "unresolved_dimensions": [
            "PRONOUN_RESOLUTION",
            "SEMANTIC_EQUIVALENCE",
            "MULTI_SOURCE_UNIQUENESS",
            "AUTHORITY_AND_TEMPORAL_VALIDITY",
            "SEMANTIC_ANSWER_COVERAGE",
            "COMPETITOR_EVIDENCE",
        ],
        "no_signal_means": "UNOBSERVED_OR_NO_PATTERN_MATCH",
    }
