"""BT004 independent shadow router. A proof never grants editorial authority."""

import re
from collections import Counter

from geo.studio.bt3_context import RETRACTION, UNCERTAIN, attribution_risk
from geo.studio.bt3_registry import INVALID
from geo.studio.bt4_semantics import analyze, verify_edit
from geo.studio.core002_patch import check
from geo.studio.engine_v3_guard import spans
from geo.studio.rd3_order import sequence_review

VERSION = "bt4-routing.1"
_DEPENDENT = re.compile(
    r"(?:^|[。！？\n])\s*(?:其|这些|该|此|前者|后者|上文|下文|除非|仅|这|那|若|另|但|随后|因此|当时|其中|以上|以下|假如|前述|原先|先|再|根据|据)|另行|另付|尚未|审批中|旧版|老方案|旧方案|附注|例外|除外|作废|已废|有误|撤销|未生效|误引|本段|下段|仅适用|仅对|按所列顺序|[\x00-\x09<>|#\x60]"
)
_QA = re.compile(r"(?:^|\n)问[：:]([^\n]+)\n答[：:]([^\n]+)")
# Require explicit independent sentence subjects. A layout operation cannot
# separate an owner from a following qualification or implicit reference.
_COMPLETE = re.compile(
    r"[\w·]{2,24}(?:位于|位於|坐落于|成立于|成立於|建于|提供|负责|采用|设有|属于|担任|拥有|现有|隶属于|包括|简称|是|为|记录由)[^。！？\r\n]{1,90}。"
)


def _layout(source, candidate, legacy_reason):
    if source == candidate:
        return "IDENTITY"
    if _DEPENDENT.search(source) or sequence_review(source, candidate):
        return None

    # Only newlines at complete sentence boundaries may change. No whitespace
    # erasure inside a digit sequence, name, or markup is allowed.
    def split(text):
        return re.split(r"(?<=。)(?:\r?\n){1,2}", text)

    s, t = split(source), split(candidate)
    if "".join(s) == "".join(t) and all(
        re.fullmatch(r"(?:[^。！？\r\n]+。)+", x) for x in s + t
    ):
        pieces = re.findall(r"[^。]+。", "".join(s))
        if all(_COMPLETE.fullmatch(x) for x in pieces):
            return "SENTENCE_BOUNDARY"
    # Whole paragraphs only. Legacy must independently establish independence.
    if (
        legacy_reason == "INDEPENDENT_BLOCKS"
        and Counter(s) == Counter(t)
        and all(
            re.fullmatch(r"[^。！？\r\n]+。", x) and re.match(r"[\w·]{2,30}", x)
            for x in s + t
        )
    ):
        return "INDEPENDENT_BLOCKS"
    return None


def route(source, candidate, questions=(), *, revoked=False):
    """Check one whole article, not an authorization to deliver extracted fragments."""
    if not isinstance(source, str) or not isinstance(candidate, str):
        raise TypeError("text")
    if (
        not isinstance(questions, (list, tuple))
        or len(questions) > 12
        or any(not isinstance(q, str) or not q.strip() for q in questions)
    ):
        raise ValueError("questions")
    out = {
        "version": VERSION,
        "authorized_for_save": False,
        "publish": False,
        "proof": None,
        "legacy": None,
        "semantic": None,
    }

    def finish(state, *reasons):
        return {**out, "state": state, "reasons": list(dict.fromkeys(reasons))}

    if revoked is not False:
        return finish("HARD_BLOCK", "REVOKED_OR_UNKNOWN_GRANT")
    if not candidate.strip() or not source.strip():
        return finish("HARD_BLOCK", "EMPTY_TEXT")
    if len(source) > 60000 or len(candidate) > 125000:
        return finish("REVIEW_REQUIRED", "OUTSIDE_VERIFIER_LIMIT")
    is_extract = bool(questions and candidate != source and candidate in source)
    mode = (
        "extract"
        if is_extract
        else "table"
        if "|" in candidate and "|" not in source
        else "rewrite"
    )
    sem = verify_edit(source, candidate, mode=mode)
    out["semantic"] = sem["state"]
    legacy, reason, wp = check(source, candidate, list(questions))
    out.update(legacy=legacy, legacy_reason=reason, legacy_wp13=wp)
    if legacy == "BLOCK":
        return finish("HARD_BLOCK", "LEGACY_BLOCK", reason)
    if sem["state"] == "HARD_BLOCK":
        return finish("HARD_BLOCK", *sem["reasons"])
    qa = _QA.findall(candidate)
    if qa and any(q not in questions for q, _ in qa):
        return finish("HARD_BLOCK", "UNKNOWN_QUESTION")
    unresolved = []
    if questions:
        bindings = analyze(source, list(questions))["bindings"]
        for b in bindings:
            if b["reason"] in {
                "SUBJECT_MISMATCH",
                "ATTRIBUTE_MISMATCH",
                "PREMISE_MISMATCH",
            }:
                return finish("HARD_BLOCK", b["reason"])
            if not b["complete_proof"]:
                unresolved.extend(["UNPROVEN_QUESTION", b["reason"]])
                continue
            expected = [source[a:z] for a, z in b["minimal_evidence"]]
            if any(s not in candidate for s in expected):
                unresolved.append("UNPROVEN_ANSWER")
            for q, a in qa:
                if q == b["question"] and a != "".join(expected):
                    return finish("HARD_BLOCK", "ANSWER_BINDING_DRIFT")
    if RETRACTION.search(source):
        return finish("HARD_BLOCK", "RETRACTED_OR_SUPERSEDED")
    if (
        UNCERTAIN.search(source)
        or INVALID.search(source)
        or _DEPENDENT.search(source)
        or attribution_risk(source, {"substantive": True, "ranges": spans(source)})
    ):
        return finish("REVIEW_REQUIRED", "SCOPE_OR_ATTRIBUTION")
    if unresolved:
        return finish("REVIEW_REQUIRED", *unresolved)
    proof = _layout(source, candidate, reason)
    out["proof"] = proof
    if legacy != "PASS" or wp != "PASS":
        return finish("REVIEW_REQUIRED", "LEGACY_REVIEW", reason)
    if proof and set(sem["reasons"]) <= {"UNPROVEN_REWRITE"}:
        return finish("AUTO_PASS", proof)
    return finish("REVIEW_REQUIRED", "UNPROVEN_REWRITE")
