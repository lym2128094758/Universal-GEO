"""Server-side decisions. Never deserialize a grant or approval from a preview request."""

from dataclasses import dataclass

from geo.build_strategy import fingerprint

VERSION = "V4-FIX001.1"
LEVELS = (
    "RAW_CANDIDATE",
    "RESEARCH_ELIGIBLE",
    "REVIEW_ELIGIBLE",
    "RECOMMENDATION_ELIGIBLE",
    "DELIVERY_ELIGIBLE",
)
ROLES = ("auditor", "researcher", "reviewer", "editor", "publisher")
ACTIONS = ("diagnose", "evaluate", "inspect", "recommend", "deliver")


@dataclass(frozen=True)
class Scope:
    source: str
    research: bool
    review: bool
    recommend: bool
    frozen: bool = False
    active: bool = True


@dataclass(frozen=True)
class Attestation:
    """Construct only from persisted, re-read approval and current business grant."""

    source: str
    candidate: str
    actor: str
    audit_id: str
    approved: bool
    business_grant: bool
    current: bool


def evaluate(
    source,
    candidate,
    scope,
    *,
    evidence,
    replayed,
    gate,
    wp,
    proof,
    anchors,
    cost,
    issues=(),
    approval=None,
):
    if type(scope) is not Scope:
        raise TypeError("server scope required")
    src, dst = fingerprint(source), fingerprint(candidate)
    checks = (
        {
            "NO_RESEARCH_GRANT": scope.research is True,
            "EXPIRED": scope.active is True,
            "STALE_VERSION": scope.source == src,
            "NO_EVIDENCE": evidence is True,
            "NO_LINEAGE": replayed is True,
            "EMPTY": bool(source.strip() and candidate.strip()),
        },
        {
            "NO_REVIEW_GRANT": scope.review is True,
            "FROZEN": not scope.frozen or candidate == source,
            "WP13_NOT_PASS": wp is True,
            "FULL_GATE_NOT_PASS": gate == "PASS",
            "CONTRACT_FAILURE": proof in ("AUTO_PASS", "REVIEW_REQUIRED"),
        },
        {
            "NO_RECOMMENDATION_GRANT": scope.recommend is True,
            "UNPROVED": proof == "AUTO_PASS",
            "INCOMPLETE_ANCHORS": anchors is True,
            "COST": type(cost) in (int, float) and 0 <= cost <= 2,
            **{x: False for x in issues},
        },
        {
            "NO_CURRENT_APPROVAL": type(approval) is Attestation
            and approval.approved is True
            and approval.business_grant is True
            and approval.current is True
            and bool(approval.actor.strip() and approval.audit_id.strip())
            and (approval.source, approval.candidate) == (src, dst)
        },
    )
    failures = {
        f"L{i}": [k for k, v in layer.items() if not v]
        for i, layer in enumerate(checks, 1)
    }
    level = next((j for j, miss in enumerate(failures.values()) if miss), 4)
    risk = (
        gate != "PASS" or not wp or proof != "AUTO_PASS" or bool(issues) or scope.frozen
    )
    return {
        "version": VERSION,
        "level": level,
        "state": LEVELS[level],
        "failures": failures,
        "roles": ROLES[: level + 1],
        "actions": ACTIONS[: level + 1],
        "experiment": (
            "none" if not level else "isolated_negative" if risk else "offline"
        ),
        "train": False,
        "draft": level >= 3 and src != dst,
        "recommend": level >= 3,
        "approval_required": level < 4,
        "save": level == 4,
        "export": level == 4,
        "publish": level == 4,
        "source_sha256": src,
        "candidate_sha256": dst,
    }
