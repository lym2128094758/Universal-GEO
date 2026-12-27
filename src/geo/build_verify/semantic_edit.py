"""Conservative independent checks for genuinely new local-model prose."""

import re
from collections import Counter

from geo.build_strategy import fingerprint
from geo.build_verify import verify

NUMBER_UNIT = re.compile(
    r"[-+－＋]?\d+(?:[.,，．]\d+)*(?:\s?(?:%|％|个百分点|万元|元|GB|MB|kW|千瓦|"
    r"小时|分钟|个月|℃|公斤|千克|人次|人|天|年|月|日|台|个))?"
)
GUARDS = re.compile(
    r"不得|不能|不允许|不适用|不超过|不低于|不包括|未达到|无须|无需|尚未|未必|不可|"
    r"禁止|不会|不支持|除非|除外|例外|仅|只在|须|必须|前提|否则|如果|同时|截至|"
    r"之前|之后|至少|至多|以上|以下|且|或者"
)
IDENTIFIERS = re.compile(r"[A-Za-z][A-Za-z0-9_+./-]{2,}|[\"“《][^\"”》\n]{2,36}[\"”》]")


def fresh_prose(
    original,
    edited,
    replacement,
    start,
    end,
    *,
    frozen=(),
    queries=(),
    independent_nli=None,
):
    before = original[start:end]
    base = verify(
        original,
        edited,
        frozen=frozen,
        queries=queries,
        source_sha256=fingerprint(original),
        patches=[{"start": start, "end": end, "before": before, "after": replacement}],
    )
    evidence = []
    for code, pattern in (
        ("QUANTITY_OR_UNIT_CHANGED", NUMBER_UNIT),
        ("QUALIFIER_OR_NEGATION_CHANGED", GUARDS),
        ("EXPLICIT_IDENTIFIER_CHANGED", IDENTIFIERS),
    ):
        if Counter(pattern.findall(before)) != Counter(pattern.findall(replacement)):
            evidence.append(code)
    directional = None
    if independent_nli is not None and not evidence and base["status"] != "BLOCKED":
        directional = {
            "source_to_candidate": independent_nli.infer(before, replacement).label,
            "candidate_to_source": independent_nli.infer(replacement, before).label,
        }
        if "CONTRADICTION" in {value.upper() for value in directional.values()}:
            evidence.append("INDEPENDENT_CONTRADICTION")
    if evidence or base["status"] == "BLOCKED":
        status = "BLOCKED"
    else:
        # A successful lexical check or small NLI model is never a natural-article approval.
        status = "REVIEW_REQUIRED"
    return {
        "status": status,
        "wp13": base,
        "guard_findings": evidence,
        "independent_nli": directional,
        "generator_is_adjudicator": False,
        "authorized_for_save": False,
    }
