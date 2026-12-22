"""Explain narrow Chinese equivalences without altering the WP13-A gate."""

import re
from dataclasses import dataclass

from geo.verification.fact_gate import compare
from geo.verification.numeric_normalizer import DIGITS, normalize

COUNTS = re.compile(r"([一二两三四五六七八九])(?=[台件名套项])")
RULES = (
    (re.compile(r"(?:不含|不包含|未包含)早餐"), "不包含早餐"),
    (re.compile(r"(?:截至|有效至)(?=\d{4}-\d{2}-\d{2})"), "截至"),
    (re.compile(r"(?:自|从)(\d{4}-\d{2}-\d{2})(?:起|开始)"), r"自\1起"),
    (re.compile(r"(?:每月|按月)(?:收费|计费)(?=\d)"), "每月收费"),
    (re.compile(r"(?:每年|按年)(?:收费|计费)(?=\d)"), "每年收费"),
)
UNSUPPORTED = re.compile(
    r"\|格|因为|所以|由于|导致|因此|该产品|它|此处|\[\d+\]|https?://"
)
BOUND = re.compile(r"\d|不包含早餐|仅|每月|每年")


@dataclass(frozen=True)
class ShadowResult:
    original: str
    shadow: str
    reason: str
    evidence_positions: tuple[tuple[int, int], tuple[int, int]]
    risk: str
    review: bool
    nli: str = "NOT_RUN"


def _normalize(text: str) -> str:
    result = COUNTS.sub(lambda m: str(DIGITS[m[1]]), normalize(text))
    for pattern, replacement in RULES:
        result = pattern.sub(replacement, result)
    return result.strip().removesuffix("。")


def assess_pair(before: str, after: str) -> ShadowResult:
    old = compare(before, after, "shadow")
    baseline = (
        "BLOCK"
        if any(f.severity == "BLOCKED" for f in old)
        else ("REVIEW" if old else "MATCH")
    )
    left, right = _normalize(before), _normalize(after)
    shadow, reason = "REVIEW", "UNPROVEN_SCOPE"
    if before.strip() and after.strip() and not UNSUPPORTED.search(before + after):
        if left == right and (
            before == after
            or (BOUND.search(left) and "\n" not in left and "\r" not in left)
        ):
            shadow, reason = "MATCH", "EXACT_SCOPED_NORMALIZATION"
        elif baseline == "BLOCK":
            shadow, reason = "BLOCK", "PROTECTED_BINDING_DIFFERS"
    return ShadowResult(
        baseline,
        shadow,
        reason,
        ((0, len(before)), (0, len(after))),
        "HIGH"
        if baseline == "BLOCK" or shadow == "BLOCK"
        else "REVIEW"
        if shadow == "REVIEW"
        else "LOW",
        baseline != "MATCH" or shadow != "MATCH",
    )
