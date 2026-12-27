"""Project closed, explicit quantity clauses onto the existing WP08 sentence nodes."""

import re
from collections import Counter

from geo.build_verify.han_counts import HAN_COUNT

# No implied subjects, omitted units, nested conditions or free-form suffixes.
CLAUSE = re.compile(
    r"(?P<subject>(?:[甲乙丙丁戊己庚辛壬癸东南西北中A-Z0-9]{1,4}(?:仓|仓库|库|区|站|厂|组|班|队|店|馆|车间|号线|号仓|号楼)|[A-Z]{1,5}[-_]?\d{1,5}))"
    r"(?P<relation>共有|配有|持有|有|：|:)"
    rf"(?P<object>{HAN_COUNT.pattern}|[0-9]{{1,8}}(?:\.[0-9]{{1,4}})?(?:公斤|千克|分钟|千瓦|小时|台|件|套|名|张|辆|个|座|箱|人|元|GB|kW))"
)
VALUE = re.compile(r"([零〇一二两兩三四五六七八九十百千万萬亿億]+|\d+(?:\.\d+)?)(.+)")


def inventory(text):
    """Return a complete parse or no proof. Never drop an unmatched clause."""
    source = text.removesuffix("。")
    parts = source.split("，")
    if not 2 <= len(parts) <= 12 or len(text) > 600:
        return []
    found = []
    offset = 0
    for part in parts:
        m = CLAUSE.fullmatch(part)
        if not m:
            return []
        value = VALUE.fullmatch(m["object"])
        if not value:
            return []
        found.append(
            {
                "subject": m["subject"],
                "relation": m["relation"],
                "value": m["object"],
                "quantity": {"value": value[1], "unit": value[2]},
                "start": offset,
                "end": offset + len(part),
            }
        )
        offset += len(part) + 1
    return found


def parallel_facts(node):
    rows = inventory(node["text"])
    for row in rows:
        start = node["start"] + row["start"]
        end = node["start"] + row["end"]
        yield {
            "subject": row["subject"],
            "attribute": "COUNT:" + row["quantity"]["unit"],
            "relation": row["relation"],
            "kind": "ATTRIBUTE",
            "value": row["value"],
            "quantity": row["quantity"],
            "conditions": [],
            "audience": [],
            "location": None,
            "exceptions": [],
            "negations": [],
            "valid_years": None,
            "as_written": node["text"][row["start"] : row["end"]],
            "citations": [],
            "locations": {
                "clause": [start, end],
                "context": [node["start"], node["end"]],
            },
            "graph_node": node["id"],
        }


def annotate(text, graph, facts):
    sentences = {s["id"]: s for s in graph["sentences"]}
    relations = []
    by_sentence = {}
    for fact in facts:
        key = fact["graph_node"]
        by_sentence.setdefault(key, []).append(fact["id"])
        sentence = sentences.get(key, {})
        raw = fact["as_written"]
        for role, (a, b) in fact["locations"].items():
            if not 0 <= a < b <= len(text) or (
                role in {"sentence", "clause", "cell"} and text[a:b].strip() != raw
            ):
                raise ValueError("WP08 evidence span mismatch")
        fact.update(
            article_version_id=graph["article_version_id"],
            source_sha256=graph["sha256"],
            support_id=graph["sha256"] + "/" + fact["id"],
            support_kind="ARTICLE_STATEMENT",
            external_support="BOUND_ACTIVE" if fact["evidence"] else "UNKNOWN",
            external_fact_promoted=False,
            comparison_markers=[
                q["comparator"]
                for q in sentence.get("quantities", [])
                if q["comparator"]
            ],
            uncertainty_markers=re.findall("预计|可能|或许|约|大概|建议|估算", raw),
            attribution=sentence.get("citations", []),
            time_mentions=sentence.get("times", []),
            polarity="NEGATIVE_CUE" if fact["negations"] else "UNKNOWN",
            unresolved=[
                "alias",
                "comparison_target",
                "sample_population",
                "disclaimer_scope",
                "cross_paragraph_scope",
            ],
        )
        relations.append({"from": fact["id"], "to": key, "relation": "DERIVED_FROM"})
    for e in graph["edges"]:
        if e["kind"] in {
            "CAUSE",
            "CONSEQUENCE",
            "CONTRAST",
            "NEXT_SENTENCE",
            "ADJACENT_SOURCE_CANDIDATE",
            "COREFERENCE_CANDIDATE",
        } and (e["source"] in by_sentence or e["target"] in by_sentence):
            relations.append(
                {"from": e["source"], "to": e["target"], "relation": e["kind"]}
            )
    return relations


def shadow_order(before, after):
    """Closed standalone inventory statements only. No authorization or save."""
    result = {
        "decision": "REVIEW_REQUIRED",
        "eligible_for_save": False,
        "scope": "STANDALONE_INVENTORY",
    }
    a, b = inventory(before), inventory(after)
    if not a or not b or before.endswith("。") != after.endswith("。"):
        return result

    def atoms(rows):
        return [(r["subject"], r["relation"], r["value"]) for r in rows]

    x, y = atoms(a), atoms(b)
    if Counter(x) != Counter(y):
        return result | {"decision": "BLOCKED", "reason": "INVENTORY_BINDING_CHANGED"}
    if (
        len({r[0] for r in x}) != len(x)
        or len({r[1] for r in x}) != 1
        or len({r["quantity"]["unit"] for r in a}) != 1
        or x == y
    ):
        return result
    return result | {"decision": "PROVEN_PERMUTATION", "clause_count": len(a)}
