"""Evidence-bounded query annotations. Lexical support cannot authorize a rewrite."""

import re
from collections import defaultdict
from hashlib import sha256

from geo.application.hybrid_retrieval import tokenize

INTENTS = (
    ("COMPARISON", r"比较|相比|区别|对比|分别|哪个.{0,16}更"),
    ("DECISION", r"推荐|怎么选|如何选|值得|购买"),
    ("AUDIENCE", r"适合谁|人群|面向|哪些人|对象"),
    ("PRICE", r"价格|费用|要多少钱|票价|收费"),
    ("DEFINITION", r"是什么|什么意思|何谓|定义|概念"),
    ("PROCEDURE", r"步骤|怎么办|如何|怎么|流程|设置方法"),
    ("LIMITATION", r"限制|前提|条件|仅|不适用|例外|可否|能否"),
    ("DURATION", r"多久|有效期|周期|时长|几天|多长时间"),
    ("LOCATION", r"在哪里|何处|哪里|地点|范围"),
    ("CAUSE", r"为什么|原因|导致"),
)
COUNT_OR_TIME = re.compile(
    r"(?:19|20)\d{2}(?:年|[-/]\d{1,2}(?:[-/]\d{1,2})?)|\d+(?:\.\d+)?\s*(?:元|日|天|岁|小时|%)"
)
NEGATION = re.compile(r"不支持|不适用|不能|不是|是否不|不可|不包括|未|禁止|没有")
EXPLICIT_NAME = re.compile(
    r"《([^》]{2,56})》|[“\"]([^”\"]{2,56})[”\"]|`([A-Za-z0-9_.-]{2,45})`"
)
BOUNDARIES = re.compile(r"[？?；;]|(?:，|,)(?=(?:另外|同时|以及|其次|还需|并且))")
LINK = re.compile(r"https?://[^\s<>]+")
PROVENANCE = frozenset(
    {"REAL_QUERY_LOG", "HUMAN_WRITTEN", "MODEL_SYNTHETIC", "UNVERIFIED_REQUEST"}
)


def _span(query, match):
    return {
        "start": match.start(),
        "end": match.end(),
        "text": query[match.start() : match.end()],
    }


def understand(query, provenance="UNVERIFIED_REQUEST"):
    if provenance not in PROVENANCE:
        raise ValueError("query provenance is required")
    if not isinstance(query, str) or not query.strip():
        raise ValueError("nonempty query required")
    intents = []
    for key, pattern in INTENTS:
        findings = [_span(query, m) for m in re.finditer(pattern, query)]
        if findings:
            intents.append({"intent": key, "markers": findings})
    start = 0
    subquestions = []
    for match in BOUNDARIES.finditer(query):
        stop = match.start()
        if query[start:stop].strip():
            subquestions.append({"text": query[start:stop], "range": [start, stop]})
        start = match.end()
    if query[start:].strip():
        subquestions.append({"text": query[start:], "range": [start, len(query)]})
    return {
        "query_id": sha256(query.encode()).hexdigest(),
        "query": query,
        "provenance": provenance,
        "intents": intents,
        "subquestions": subquestions,
        "entity_mentions": [_span(query, m) for m in EXPLICIT_NAME.finditer(query)],
        "time_or_quantity": [_span(query, m) for m in COUNT_OR_TIME.finditer(query)],
        "negative_wording": [_span(query, m) for m in NEGATION.finditer(query)],
        "unspoken_requirement": None,
        "interpretation": "EXPLICIT_LANGUAGE_CUES_ONLY",
    }


def evidence_matches(text, layout, query, *, facts=None):
    """Predeclare lexical support, opposition cues and missing verification separately."""
    terms = {x for x in tokenize(query["query"]) if len(x) > 1}
    focus = [v["text"].strip('《》“”"`') for v in query["entity_mentions"]]
    annotations = defaultdict(list)
    for row in layout["sentences"]:
        a, b = row["codepoints"]
        phrase = text[a:b]
        term_hits = terms.intersection(tokenize(phrase))
        if len(term_hits) < min(2, len(terms)) or not term_hits:
            continue
        if focus and not any(name in phrase for name in focus):
            continue
        item = {
            "sentence": row["id"],
            "block": row["block_id"],
            "codepoints": [a, b],
            "coverage": len(term_hits) / len(terms),
            "citation_marker": bool(LINK.search(phrase)),
            "evidence_status": "LEXICAL_ANCHOR",
            "authorization": "UNVERIFIED_SOURCE_PROSE",
        }
        annotations["supporting_anchors"].append(item)
        if bool(query["negative_wording"]) != bool(NEGATION.search(phrase)):
            annotations["opposing_cues"].append(item)
    ranked = sorted(
        annotations["supporting_anchors"],
        key=lambda row: (-row["coverage"], row["codepoints"]),
    )
    blocks = {r["block"] for r in ranked[:5]}
    status = "SEMANTIC_SUPPORT_UNRESOLVED"
    if not terms:
        status = "UNDETERMINED_QUERY_SEGMENTATION"
    elif not ranked:
        status = "NO_LOCATED_LEXICAL_EVIDENCE"
    elif len(blocks) >= 3:
        status = "LEXICAL_ANCHORS_DISTRIBUTED"
    matched_facts = {}
    for fact in (facts or {}).get("facts", []):
        places = fact.get("locations", {})
        source_range = places.get("sentence") or places.get("cell")
        if not source_range:
            continue
        a, b = source_range
        if any(
            hit["codepoints"][0] < b and a < hit["codepoints"][1] for hit in ranked[:12]
        ):
            matched_facts[fact["id"]] = {
                "fact_id": fact["id"],
                "subject": fact["subject"],
                "relative_evidence": source_range,
                "authorization": fact["authorization"],
                "relation": fact["relation"],
                "valid_years": fact["valid_years"],
            }
    relevant_conflicts = [
        edge
        for edge in (facts or {}).get("relationships", [])
        if edge["from"] in matched_facts
        and edge["to"] in matched_facts
        and edge["relation"]
        in {"POSSIBLE_CONFLICT", "CONFLICT", "CANCELLATION_CANDIDATE"}
    ]
    return {
        "query_id": query["query_id"],
        "assessment": status,
        "supporting_anchors": ranked[:12],
        "opposing_cues": annotations["opposing_cues"][:12],
        "associated_explicit_facts": list(matched_facts.values()),
        "possible_fact_conflicts": relevant_conflicts,
        "verified_complete": None,
        "verified_conflict": None,
    }
