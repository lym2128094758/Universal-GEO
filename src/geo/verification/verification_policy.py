"""Explicit disposition priorities. All current reports remain unreleased."""

from geo.verification.fact_gate import Finding
from geo.verification.verification_result import Mode, Status


def disposition(findings: list[Finding], mode: Mode) -> Status:
    for outcome in (
        "BLOCKED",
        "REVIEW_REQUIRED",
        "INSUFFICIENT_EVIDENCE",
        "VERIFIER_UNAVAILABLE",
    ):
        if any(item.severity == outcome for item in findings):
            return outcome
    return "PASS" if mode == "OFFLINE_RESEARCH" else "VERIFIER_UNAVAILABLE"


def group(findings: list[Finding]) -> list[dict]:
    unique = {}
    for item in findings:
        unique.setdefault(item.root, set()).add(item.code)
    return [
        {"root": key, "codes": sorted(codes)} for key, codes in sorted(unique.items())
    ]
