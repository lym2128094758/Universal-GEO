"""Conservative local facts check. Semantic equivalence is deferred to WP13."""

import re

from geo.generation.patch_engine import fail

FACT_MARKERS = re.compile(
    r"[0-9０-９]|不含|未含|含住宿|禁止|不接受|仅限|除外|不得|适用|优惠|期限|"
    r"免责声明|资质|认证|许可|负责|由.+(?:生产|制造|开发)|http[s]?://|"
    r"美元|人民币|元[/／]|百分点|型号|专利|承诺|税|每月|每年",
)
CLAUSE_END = re.compile(r"(?<=[。！？；!?;\n])")
QUANTITY = re.compile(
    r"(?P<value>[+\-−]?[0-9０-９]+(?:[.．][0-9０-９]+)?)\s*"
    r"(?P<unit>个百分点|人民币|美元|毫秒|千瓦时|毫米|公里|小时|分钟|月份|公斤|℃|°C|%|％|元|年|月|日|台|个|W|V|mA)?"
)
NEUTRAL = re.compile(r"(?m)^\s*(?:#{1,6} +|\*\*要点[：:]\*\* *|要点[：:] *)")


def _content(value: str) -> str:
    return re.sub(r"[ \t]+", " ", NEUTRAL.sub("", value)).strip()


def _clauses(value: str) -> list[tuple[str, int, int]]:
    result = []
    left = 0
    for right in [*(m.end() for m in CLAUSE_END.finditer(value)), len(value)]:
        item = value[left:right]
        clause = _content(item)
        if clause:
            result.append((clause, left, right))
        left = right
    return result


def facts(text: str, block_id: str) -> list[dict]:
    result = []
    for clause, start, end in _clauses(text):
        if not FACT_MARKERS.search(clause):
            continue
        quantities = list(QUANTITY.finditer(clause))
        for match in quantities or [None]:
            unit = match["unit"] if match else None
            # An exact clause lock binds its observed subject/predicate and
            # qualifiers as a whole. No inferred semantic roles are promoted.
            result.append(
                {
                    "subject": clause[: match.start()].strip() if match else None,
                    "predicate": clause,
                    "value": match["value"] if match else None,
                    "unit": unit,
                    "currency": unit if unit in {"元", "美元", "人民币"} else None,
                    "period": next(
                        (x for x in ("每月", "每年", "/月", "/年") if x in clause), None
                    ),
                    "condition": clause
                    if re.search(r"仅限|适用|优惠|条件|不含|包含", clause)
                    else None,
                    "qualifier": clause,
                    "polarity": "NEGATED"
                    if re.search(r"不含|禁止|未含|不接受|不得", clause)
                    else "UNCLASSIFIED",
                    "valid_time": None,
                    "source_fact_id": None,
                    "source_block_id": block_id,
                    "source_span": [start, end],
                }
            )
    return result


def verify_change(
    before: str,
    after: str,
    block_id: str,
    authorized: dict[str, str],
    cited: list[str],
    *,
    known_alias: tuple[str, str] | None = None,
) -> dict:
    """Require identical existing clauses plus explicit attested evidence additions."""
    expected_before = before
    if known_alias and before.count(known_alias[0]) == 1:
        expected_before = before.replace(*known_alias, 1)
    old = [item for item, *_ in _clauses(expected_before)]
    new = [item for item, *_ in _clauses(after)]
    additions = {}
    if not set(cited) <= authorized.keys():
        raise fail(
            "ERR_GENERATION_FACT_UNAUTHORIZED",
            "A cited fact is outside the slot whitelist.",
        )
    for fact_id in cited:
        for item, *_ in _clauses(authorized[fact_id]):
            additions[item] = fact_id
    original_index = 0
    observed_citations = set()
    for item in new:
        if original_index < len(old) and item == old[original_index]:
            original_index += 1
        elif item in additions and additions[item] not in observed_citations:
            observed_citations.add(additions[item])
        else:
            raise fail(
                "ERR_GENERATION_FACT_REVIEW_REQUIRED",
                "A changed source clause requires facts review.",
            )
    if original_index != len(old) or observed_citations != set(cited):
        raise fail(
            "ERR_GENERATION_FACT_REVIEW_REQUIRED",
            "Source clauses or evidence bindings are missing.",
        )
    origin = facts(before, block_id)
    count = sum(entry["value"] is not None for entry in origin)
    associated = len(origin)
    conditions = sum(entry["condition"] is not None for entry in origin)
    return {
        "status": "EXACT_CLAUSE_GUARD_PASSED",
        "original_facts": origin,
        "original_numeric_values": {
            "passed": count,
            "total": count,
            "ratio": 1 if count else None,
        },
        "entity_value_bindings": {
            "passed": count,
            "total": count,
            "ratio": 1 if count else None,
        },
        "qualifiers_held": {
            "passed": conditions,
            "total": conditions,
            "ratio": 1 if conditions else None,
        },
        "fact_deletion": {
            "passed": 0,
            "total": associated,
            "ratio": 0 if associated else None,
        },
        "new_authorized_numbers": {
            "passed": sum(
                len(QUANTITY.findall(authorized[f])) for f in observed_citations
            ),
            "total": sum(
                len(QUANTITY.findall(authorized[f])) for f in observed_citations
            ),
        },
        "unverified_fact_ratio": None,
        "needs_semantic_review": True,
    }
