"""Fail-closed research adapter. No authority to change registered operations or gates."""

import re
from dataclasses import asdict, dataclass
from difflib import SequenceMatcher

from geo.application import unified_competition as first
from geo.studio import review001

SPLIT = "RESEARCH_SENTENCE_SPLIT"
PRIOR = "MISSING_PREREQUISITE:STR_CORE_0009:STR_CORE_0011"
SNAPSHOT = "2026-12-30"
# Guard both sides of an inserted seam. No cross-sentence semantic inference.
LINK = re.compile(
    r"^(?:如果|假如|只有|除非|如遇|即使|否则|才可|须|仅|要是|尽管|虽然|只要|相反|"
    r"不含|不包括|仍须|条件|前提|例外|限制|补充|注意|适用|其中|以上|同上|并非|"
    r"本项|对于上述|反之|前述|有效期|以此|名为|另外|同一|该|它|其|他|她|曾|"
    r"尚|但|而|这|那|此|若|除|则|另|仅限|未|不适用|不得|限于|只限|且|也|方可)"
)
QUALIFIER = re.compile(
    r"仅限|只限|不得|必须|有效期|限于|禁止|除外|例外|不含|不包括|不适用|仅适用|"
    r"适用于|须先|须经|需提前|须提前|如果|除非|只有|否则|才可|方可|仅在|前提|条件是|以.+为准"
)
AMBIGUOUS = re.compile(
    r"同名|同姓|另指|又指|也可指|分别指|消歧|前者|后者|二者|上述两|两者"
)
GENERIC = re.compile(
    r"^(?:[0-9０-９一二三四五六七八九〇零十]+[年月日]|根据|目前|由于|当时|我们|在|关于|其中|这|该|他|她|其|它)"
)


@dataclass(frozen=True)
class SplitProof:
    """A one-snapshot structural witness, never an external fact authorization."""

    article_version_id: str
    candidate_id: str
    evidence_id: str
    start_byte: int
    end_byte: int
    source: str
    valid_on: str
    rule: str = "source-exact-seams-v1"


def _anchor(source, run, questions):
    if GENERIC.search(run) or AMBIGUOUS.search(source):
        return False
    # A unique literal topic at the beginning of the selected run. Reject
    # repeated names and any ambiguity between separate textual occurrences.
    head = re.match(r"[\u3400-\u9fffA-Za-z]{3,24}", run)
    if head is None:
        return False
    for size in range(len(head[0]), 2, -1):
        key = head[0][:size]
        if any(key in q for q in questions):
            return source.count(key) == 1
    return False


def prove_split(context, candidate, *, as_of=SNAPSHOT):
    """Prove exact identity, source range, both seams and existing full-draft veto."""
    if as_of != SNAPSHOT or context.platform != "GE-02" or first.guard(context):
        raise ValueError("OUT_OF_SCOPE")
    s = context.source
    if (
        candidate.method != "FOCUS"
        or candidate.operation_ids != ("OP_11C",)
        or candidate.preconditions != (PRIOR,)
        or candidate.verification_status != "HARD_BLOCKED"
    ):
        raise ValueError("NOT_MAPPING_ONLY")
    text = first.replay(s, candidate)
    original = review001.alternatives(s, context.questions).get("FOCUS")
    if (
        not original
        or original["text"] != text
        or first.replay(text, candidate, True) != s
    ):
        raise ValueError("BINDING")
    a, b = original["range"]
    if not 0 <= a < b <= len(s):
        raise ValueError("RANGE")
    run = s[a:b]
    before, after = s[:a], s[b:]
    left = "\n\n" if before and not before.endswith("\n") else ""
    right = "\n\n" if after and not after.startswith("\n") else ""
    if (
        not (left or right)
        or text != before + left + run + right + after
        or run[-1] not in "。！？"
        or (left and before[-1] not in "。！？")
        or s.count(run) != 1
    ):
        raise ValueError("NOT_EXACT_SPLIT")
    for inserted, preceding, following in ((left, before, run), (right, run, after)):
        if not inserted:
            continue
        first_clause = re.split(r"[。！？\n]", following.strip(), maxsplit=1)[0]
        final_clause = re.split(r"[。！？\n]", preceding.rstrip("。！？\n"))[-1]
        if QUALIFIER.search(first_clause) or QUALIFIER.search(final_clause):
            raise ValueError("DEPENDENT_SEAM")
        if LINK.search(following.strip()) or review001.DEPEND.search(following.strip()):
            raise ValueError("DEPENDENT_SEAM")
    if not _anchor(s, run, context.questions):
        raise ValueError("AMBIGUOUS_OR_MISSING_ANCHOR")
    # Do not accept a cached reason or a caller-supplied veto map. Recompile
    # against the current workbench and enforce the original budget and graph.
    actual = first.compile_candidate(context, "FOCUS", text)
    if actual.preconditions != (PRIOR,):
        raise ValueError("ADDITIONAL_VETO")
    if actual != candidate:
        raise ValueError("RECEIPT_DRIFT")
    return SplitProof(
        first.digest(s),
        candidate.candidate_id,
        first.digest(run),
        len(before.encode()),
        len(s[:b].encode()),
        "FROZEN_SOURCE_VISIBLE_QUESTIONS",
        SNAPSHOT,
    )


def validate_proof(context, candidate, proof, *, as_of=SNAPSHOT):
    if not isinstance(proof, SplitProof) or proof != prove_split(
        context, candidate, as_of=as_of
    ):
        raise ValueError("PROOF_DRIFT")
    return True


def _recheck_existing(context, candidate):
    """Recompute the original generation path, operation and full-draft gates."""
    text = first.replay(context.source, candidate)
    if first.replay(text, candidate, True) != context.source:
        raise ValueError("REVERSE")
    if candidate.method == "MOVE":
        r = review001.alternatives(context.source, context.questions).get("MOVE")
        bound = (
            r is not None
            and r["text"] == text
            and review001.verify(context.source, context.questions, r)
        )
    else:
        offers = first.generate_edits(
            context.source, list(context.questions), mode="faithful", budget=1000
        )
        bound = any(
            r["mechanism"] == candidate.method
            and r["text"] == text
            and r["state"] != "HARD_BLOCK"
            and first.verify_operation(context.source, r)
            for r in offers[1:]
        )
    if not bound:
        raise ValueError("GENERATOR_DRIFT")
    actual = first.compile_candidate(context, candidate.method, text)
    # Selection metadata is written after eligibility and cannot prove it.
    if actual.verification_status != "PENDING_REVIEW" or actual != candidate.model_copy(
        update={
            "selection_status": actual.selection_status,
            "fallback_reason": actual.fallback_reason,
        }
    ):
        raise ValueError("RECEIPT_DRIFT")


def eligibility(context, candidate, *, as_of=SNAPSHOT):
    """Return independent research eligibility; retain every production restriction."""

    def result(ok, reason, proof=None):
        return {
            "eligible": ok,
            "operation": operation,
            "reason": reason,
            "proof": asdict(proof) if proof else {},
        }

    operation = "UNKNOWN"
    if not isinstance(context, first.Context) or not isinstance(
        candidate, first.Candidate
    ):
        return result(False, "INVALID_CONTRACT")
    if candidate.method in first.CONTROLS:
        return result(False, "CONTROL_ONLY")
    operation = (
        SPLIT if candidate.method == "FOCUS" else "|".join(candidate.operation_ids)
    )
    try:
        if as_of != SNAPSHOT or context.platform != "GE-02":
            return result(False, "OUT_OF_SCOPE")
        if candidate.generation_status != "SUCCESS":
            return result(False, "NOT_GENERATED")
        if candidate.method == "FOCUS" and candidate.preconditions == (PRIOR,):
            witness = prove_split(context, candidate, as_of=as_of)
            return result(True, "SHADOW_EXACT_SPLIT", witness)
        if (
            candidate.preconditions
            or candidate.verification_status != "PENDING_REVIEW"
            or candidate.score is None
        ):
            return result(False, "|".join(candidate.preconditions) or "UNVERIFIED")
        if candidate.method == "FOCUS":
            return result(False, "NOT_MAPPABLE_AS_HEADING")
        if first.guard(context):
            return result(False, "SCOPE")
        _recheck_existing(context, candidate)
        return result(True, "PRIOR_GATE_VERIFIED")
    except (
        ValueError,
        PermissionError,
        KeyError,
        TypeError,
        AttributeError,
        IndexError,
    ) as exc:
        label = str(exc)
        return result(
            False, label if re.fullmatch(r"[A-Z_]{2,40}", label) else "INVALID_BINDING"
        )


def budget_components(context, candidate):
    """Reprice the frozen diff. Movement overlap is diagnostic only."""
    s = context.source
    t = first.replay(s, candidate)
    removed = []
    added = []
    for op, a, b, c, d in SequenceMatcher(None, s, t, autojunk=False).get_opcodes():
        if op != "equal":
            removed.append(s[a:b])
            added.append(t[c:d])
    left, right = "".join(removed), "".join(added)
    charged = len(left) + len(right)
    if charged != candidate.cost or len(candidate.target_blocks) != 1:
        raise ValueError("BUDGET_DRIFT")
    span = candidate.target_blocks[0]
    paragraph_count = 1 + max(span.before.count("\n"), span.after.count("\n"))
    ratio = first.registry().cards[candidate.strategy_id]["definition"][
        "hard_constraints"
    ]["max_edit_ratio"]
    ratio_limit = int(len(s) * ratio)
    # Infer a relocation only by replaying the full source splice. SequenceMatcher
    # may align the lead with another repeated prefix or select the shorter side.
    lead, divider, rest = t.partition("\n\n")
    at = s.find(lead)
    moved = (
        len(lead)
        if divider
        and at > 0
        and s.count(lead) == 1
        and s[:at] + s[at + len(lead) :] == rest
        else 0
    )
    return {
        "removed": len(left),
        "added": len(right),
        "charged": charged,
        "exact_moved_chars": moved,
        "double_charge_exact": int(moved > 0 and charged == 2 * moved + 2),
        "once_diagnostic": moved + 2 if moved else "UNKNOWN",
        "max_chars": context.chars,
        "ratio_limit": ratio_limit,
        "paragraphs": paragraph_count,
        "max_paragraphs": context.paragraphs,
        "char_over": int(charged > context.chars),
        "ratio_over": int(charged > ratio_limit),
        "paragraph_over": int(paragraph_count > context.paragraphs),
    }
