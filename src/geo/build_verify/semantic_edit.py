"""Conservative independent checks for genuinely new local-model prose."""

import re
from collections import Counter

from geo.build_strategy import fingerprint
from geo.build_verify import verify
from geo.build_verify.han_counts import compare as compare_counts
from geo.build_verify.relation_shadow import alert
from geo.verification.numeric_normalizer import normalize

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


def canonical_locked_text(text):
    """Prove only whole-slot literal parallels under the existing unit normalizer."""
    text = normalize(text)
    text = re.sub(r"不低于(?=[0-9])", "至少", text)
    text = re.sub(r"不高于(?=[0-9])", "至多", text)
    return re.sub(r"\n[ \t]*\n+", "\n\n", text.strip())


def edit_kind(before, after):
    """Surface classification for counting drafts only. Never proves equivalence."""
    if before == after:
        return "UNCHANGED"
    if re.sub(r"\s+", "", before) == re.sub(r"\s+", "", after):
        return "WHITESPACE_ONLY"
    # Only removal/addition of paired bold markers; preserve decimals, signs and code.
    if not any(token in before + after for token in ("\\", chr(96), "<", ">")):
        bold = r"(?<!\*)\*\*([^*\n]+)\*\*(?!\*)"
        if re.sub(bold, r"\1", before) == re.sub(bold, r"\1", after):
            return "MARKUP_ONLY"
    return "TEXT_CHANGE"


def missing_causal_context(before, after):
    """Flag loss of an explicit reason, not absence of the connective alone."""
    for match in re.finditer(
        r"([^。！？；，,\n]{12,})[，,](?:因此|因而|所以|故而|由此)", before
    ):
        # Require a long, wholly unaligned tail just before the causal link.
        tail = match[1][-12:]
        if not any(tail[i : i + 3] in after for i in range(len(tail) - 2)):
            return True
    return False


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
    kind = edit_kind(before, replacement)
    base = verify(
        original,
        edited,
        frozen=frozen,
        queries=queries,
        source_sha256=fingerprint(original),
        patches=[{"start": start, "end": end, "before": before, "after": replacement}],
    )
    evidence = []
    stages = {
        "L0_SOURCE_AND_PATCH": "PASS",
        "L1_LOCAL_MARKERS": "PASS",
        "L2_FACTS_AND_SOURCE": base["status"],
        "L3_INDEPENDENT_NLI": "NOT_RUN",
        "L4_CROSS_BLOCK_CONTEXT": "NOT_INDEPENDENTLY_CONFIRMED",
        "L5_HUMAN_REVIEW": "PENDING",
    }
    patch_blockers = {
        "SOURCE_HASH_MISMATCH",
        "EMPTY_CANDIDATE",
        "CONTINUATION_FROZEN_RANGE_UNRESOLVED",
        "FROZEN_RANGE",
        "PATCH_MISMATCH",
        "PATCH_REPLAY_MISMATCH",
    }
    structural = [
        finding["code"]
        for finding in base["findings"]
        if finding["code"] in patch_blockers
        or "PATCH" in finding["code"]
        or "FROZEN" in finding["code"]
    ]
    if structural:
        stages["L0_SOURCE_AND_PATCH"] = "BLOCKED"
    canonical_aligned = base["status"] == "PASS" and canonical_locked_text(
        before
    ) == canonical_locked_text(replacement)
    for code, pattern in (
        ("QUANTITY_OR_UNIT_CHANGED", NUMBER_UNIT),
        ("QUALIFIER_OR_NEGATION_CHANGED", GUARDS),
        ("EXPLICIT_IDENTIFIER_CHANGED", IDENTIFIERS),
    ):
        if not canonical_aligned and Counter(pattern.findall(before)) != Counter(
            pattern.findall(replacement)
        ):
            evidence.append(code)
    counts = compare_counts(before, replacement)
    if counts["explicit_binding_change"]:
        evidence.append("EXPLICIT_COUNT_SUBJECT_CHANGED")
    if counts["count_change"]:
        evidence.append("CHINESE_COUNT_OR_CLASSIFIER_CHANGED")
    if missing_causal_context(before, replacement) and any(
        row["code"] == "ORIGINAL_CLAIM_OMITTED" for row in base["findings"]
    ):
        evidence.append("CAUSAL_CONTEXT_OMISSION_RISK")
    if evidence:
        stages["L1_LOCAL_MARKERS"] = "BLOCKED"
    directional = None
    if (
        kind == "TEXT_CHANGE"
        and independent_nli is not None
        and not evidence
        and base["status"] != "BLOCKED"
    ):
        directional = {
            "source_to_candidate": independent_nli.infer(before, replacement).label,
            "candidate_to_source": independent_nli.infer(replacement, before).label,
        }
        labels = {value.upper() for value in directional.values()}
        stages["L3_INDEPENDENT_NLI"] = (
            "CONTRADICTION"
            if "CONTRADICTION" in labels
            else "MUTUAL_ENTAILMENT_REVIEW_ONLY"
            if labels == {"ENTAILMENT"}
            else "UNRESOLVED"
        )
        if "CONTRADICTION" in labels:
            evidence.append("INDEPENDENT_CONTRADICTION")
    if evidence or base["status"] == "BLOCKED":
        status = "BLOCKED"
    elif kind != "TEXT_CHANGE":
        status = "NO_SUBSTANTIVE_EDIT"
    else:
        # A successful lexical check or small NLI model is never a natural-article approval.
        status = "REVIEW_REQUIRED"
    return {
        "status": status,
        "edit_kind": kind,
        "semantic_review_eligible": status == "REVIEW_REQUIRED",
        "wp13": base,
        "guard_findings": evidence,
        "relation_shadow": alert(before, replacement),
        "review_flags": ["AMBIGUOUS_COUNT_OR_COMPOUND"]
        if counts["ambiguous_change"]
        else [],
        "whole_slot_controlled_equivalence": canonical_aligned,
        "independent_nli": directional,
        "stages": stages,
        "generator_is_adjudicator": False,
        "authorized_for_save": False,
    }
