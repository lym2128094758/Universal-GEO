"""Read-only, exhaustive strategy graph checks and scoped admission faults."""

import sys
from dataclasses import fields, replace
from datetime import UTC, datetime, timedelta
from itertools import product
from pathlib import Path
from uuid import UUID

from geo.domain.state_machines import TRANSITIONS
from geo.studio.v4_lifecycle import (
    Scope,
    State,
    StrategyPolicy,
    TransitionEvidence,
    monitor,
    transition,
)
from scripts.bt_history import write
from scripts.fix001_feedback import HUB

PROTECTED = {
    State.S4_OFFLINE_L1,
    State.S5_SIM_RAG_L2,
    State.S6_LIVE_RCT_L3,
    State.S7_CONDITIONAL_CANARY,
    State.S8_PRODUCTION,
}
AT = datetime(2026, 1, 25, tzinfo=UTC)
DAY = timedelta(days=1)


def graph():
    proof = TransitionEvidence(
        **{v.name: UUID(int=i + 1) for i, v in enumerate(fields(TransitionEvidence))}
    )
    result = []

    def attempt(a, b, p, resolve):
        try:
            assert transition(a, b, p, verify=resolve) == b
            return "EDGE_ONLY"
        except PermissionError:
            return "DENIED"
        except ValueError:
            return "INVALID"

    for current, target in product(State, repeat=2):
        valid = target in TRANSITIONS[current]
        # Simulated references in an isolated pure state-machine call; no records are approved.
        resolver = lambda x, y, r, c=current, t=target: x == c and y == t and r == proof
        allow = attempt(current, target, proof, resolver)
        absent = attempt(current, target, proof, None)
        untrusted = attempt(current, target, proof, lambda *_: False)
        no_signoff = attempt(
            current, target, replace(proof, approval_id=None), resolver
        )
        no_recheck = attempt(
            current, target, replace(proof, reverification_id=None), resolver
        )
        expected = "EDGE_ONLY" if valid else "INVALID"
        assert allow == expected
        assert (
            absent
            == untrusted
            == ("DENIED" if valid and target in PROTECTED else expected)
        )
        if valid and target in PROTECTED:
            assert no_signoff != "EDGE_ONLY" and no_recheck != "EDGE_ONLY"
        if current == State.S11_REVERIFY_OR_REVISE and target in (
            State.S7_CONDITIONAL_CANARY,
            State.S8_PRODUCTION,
        ):
            assert no_recheck == "INVALID"
        result.append(
            {
                "start": current.value,
                "target": target.value,
                "edge": int(valid),
                "fixture_reference": allow,
                "missing_resolver": absent,
                "untrusted_resolver": untrusted,
                "approval_removed": no_signoff,
                "reverification_removed": no_recheck,
                "written": 0,
            }
        )
    return result


def cases():
    scope = Scope(
        "qa", "V4-FIX", "params", "model-A", "platform-A", "GE-02", "retail", "short"
    )
    policy = StrategyPolicy(
        1,
        AT - 10 * DAY,
        AT + DAY,
        "fixture",
        AT - DAY,
        AT + DAY,
        5 * 86400,
        ("model-A",),
    )
    records = [
        {
            "id": str(i),
            "scope": scope.key,
            "kind": "paired_outcome",
            "training": True,
            "gain": 0.1,
            "at": (AT - i * DAY).isoformat(),
            "expires": (AT + DAY).isoformat(),
        }
        for i in range(4)
    ]
    rows = []

    def check(name, why, *, request=scope, p=policy, events=records, expected=4, **kw):
        decision = monitor(scope, request, p, AT, events, **kw)
        assert decision["events"] == expected and not decision["automatic_promotion"]
        assert decision["status"] == ("HOLD" if why else "SHADOW")
        if why:
            assert why in decision["reasons"]
        rows.append(
            {
                "case": name,
                "status": decision["status"],
                "retained": decision["events"],
                "reasons": "|".join(decision["reasons"]),
                "promotion": 0,
            }
        )

    check("validated_replay", "")
    for item in fields(Scope):
        check(
            "changed_" + item.name,
            item.name.upper() + "_CHANGED",
            request=replace(scope, **{item.name: "other"}),
        )
    check("stale", "STALE_EVIDENCE", p=replace(policy, last_verified_at=AT - 6 * DAY))
    check(
        "authorization_end", "EXPIRED_AUTHORIZATION", p=replace(policy, valid_until=AT)
    )
    check(
        "future_check", "NEVER_VERIFIED", p=replace(policy, last_verified_at=AT + DAY)
    )
    check("due", "REVIEW_DUE", p=replace(policy, next_review_at=AT))
    check(
        "emergency",
        "EMERGENCY_SUSPENSION",
        p=replace(policy, suspension_reason="EMERGENCY_SUSPENSION"),
    )
    check("review", "REVIEW_DUE", p=replace(policy, review_required=True))
    check("pause", "PAUSED", paused=True)
    check("cold", "COLD_START", events=[], expected=0)
    check("withdraw_one", "", revoked={"1"}, expected=3)
    check("withdraw_scope", "CONSENT_REVOKED", revoked={scope.key}, expected=0)
    check(
        "no_machine_label",
        "COLD_START",
        events=[r | {"kind": "machine_review"} for r in records],
        expected=0,
    )
    check(
        "no_proxy",
        "COLD_START",
        events=[r | {"kind": "retrieval_proxy"} for r in records],
        expected=0,
    )
    check(
        "unapproved_feedback",
        "COLD_START",
        events=[r | {"training": False} for r in records],
        expected=0,
    )
    check("idempotent", "", events=records * 2)
    check("drift", "EFFECT_DECAY", events=[r | {"gain": -0.5} for r in records])
    check(
        "fresh_scope_reverified", "", p=replace(policy, version=2, last_verified_at=AT)
    )
    for name, change in [
        ("contradictory_id", {"gain": -0.2}),
        ("invalid_expiry", {"expires": AT.isoformat()}),
        ("nan", {"id": "extra", "gain": float("nan")}),
        ("no_timezone", {"at": "2026-01-24T00:00:00"}),
    ]:
        try:
            monitor(scope, scope, policy, AT, [*records, records[0] | change])
        except ValueError:
            rows.append(
                {
                    "case": name,
                    "status": "REJECTED",
                    "retained": None,
                    "reasons": "INVALID_INPUT",
                    "promotion": 0,
                }
            )
        else:
            raise AssertionError(name)
    return rows


def run(out):
    edges = graph()
    faults = cases()
    for root in (HUB, out):
        write(root / "fix11-transitions.csv", edges)
        write(root / "fix11-faults.csv", faults)
    assert len(edges) == 196
    print(
        {
            "edges": sum(r["edge"] for r in edges),
            "protected": sum(r["missing_resolver"] == "DENIED" for r in edges),
            "scenarios": len(faults),
            "written": 0,
        }
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
