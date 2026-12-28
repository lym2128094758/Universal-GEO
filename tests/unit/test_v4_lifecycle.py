import csv
from dataclasses import replace
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

import pytest

from geo.studio.engine_v4_review import review_pair
from geo.studio.v4_lifecycle import (
    Scope,
    State,
    StrategyPolicy,
    TransitionEvidence,
    decide,
    discover,
    drift,
    monitor,
    review_event,
    transition,
)

AT = datetime(2026, 1, 15, tzinfo=UTC)
DAY = timedelta(days=1)
SCOPE = Scope("lead", "r1", "v1", "m1", "simulation", "a1", "it", "short")
POLICY = StrategyPolicy(
    1, AT - 5 * DAY, AT + DAY, "test", AT, evidence_window_seconds=4 * 86400
)
DATA = [
    {
        "id": str(i),
        "scope": SCOPE.key,
        "kind": "paired_outcome",
        "gain": 0.1,
        "at": (AT - i * DAY).isoformat(),
        "expires": (AT + DAY).isoformat(),
    }
    for i in range(3)
]


def test_expiry_consent_and_duplicates():
    expired = DATA[1] | {"id": "x", "expires": AT.isoformat()}
    future = DATA[1] | {"id": "f", "at": (AT + DAY / 2).isoformat()}
    missing = DATA[0] | {"id": "u", "gain": None}
    source = DATA * 2 + [
        expired,
        future,
        missing,
        DATA[0] | {"id": "held", "training": False},
    ]
    ok = monitor(SCOPE, SCOPE, POLICY, AT, source)
    assert (
        ok["events"] == 3 and ok["status"] == "SHADOW" and not ok["automatic_promotion"]
    )
    assert monitor(SCOPE, SCOPE, POLICY, AT, source, revoked={"2"})["status"] == "HOLD"
    assert monitor(SCOPE, SCOPE, POLICY, AT, source, revoked={SCOPE.key})["events"] == 0
    with pytest.raises(ValueError):
        monitor(SCOPE, SCOPE, POLICY, AT, source + [DATA[0] | {"gain": -0.1}])


@pytest.mark.parametrize(
    "field",
    [
        "operation",
        "strategy_version",
        "parameter_version",
        "model_version",
        "platform",
        "algorithm",
        "industry",
        "article_type",
    ],
)
def test_wrong_scope_never_edits(field):
    newer = replace(SCOPE, **{field: "different"})
    state = monitor(SCOPE, newer, POLICY, AT, DATA)
    preview = {
        "selected_id": "lead",
        "blocked": False,
        "candidates": [{"id": "lead", "eligible": True, "scores": [0.5]}],
    }
    assert decide(preview, SCOPE, state)["id"] == "noop"
    live = monitor(SCOPE, SCOPE, POLICY, AT, DATA)
    assert decide(preview, SCOPE, live) == {
        "id": "lead",
        "authorized_for_save": False,
        "status": "SHADOW",
    }
    with pytest.raises(ValueError):
        decide(preview, newer, live)


def test_drift_reversal_and_sticky_alarm():
    assert not drift([0.2] * 7)["alarm"]
    assert drift([-0.01] * 6)["alarm"]
    assert drift([-0.4] * 3 + [0.5] * 100)["alarm"]
    with pytest.raises(ValueError):
        drift([float("nan")])


def test_candidate_not_production():
    proof = TransitionEvidence(
        decision_id=UUID(int=1), replication_id=UUID(int=2), approval_id=UUID(int=3)
    )
    with pytest.raises(ValueError):
        transition(State.S3_NOVELTY_AUDIT, State.S8_PRODUCTION, proof)
    with pytest.raises(PermissionError):
        transition(State.S7_CONDITIONAL_CANARY, State.S8_PRODUCTION, proof)
    with pytest.raises(ValueError):
        transition(
            State.S11_REVERIFY_OR_REVISE,
            State.S8_PRODUCTION,
            proof,
            verify=lambda *_: True,
        )
    assert (
        transition(
            State.S7_CONDITIONAL_CANARY,
            State.S8_PRODUCTION,
            proof,
            verify=lambda a, b, p: p == proof,
        )
        == State.S8_PRODUCTION
    )
    rows = [
        {
            "family": i,
            "split": "train",
            "arm": "A3",
            "operation": "lead",
            "topic": "art",
            "y": y,
        }
        for i, y in enumerate([1, 0.5, -0.5])
    ]
    rule = discover(rows)[0]
    assert rule["status"] == "CONFLICT"
    assert discover(rows, [rule["key"]])[0]["status"] == "DUPLICATE"
    with pytest.raises(ValueError):
        discover([rows[0] | {"split": "test"}])


def test_machine_review_is_not_a_label():
    source = "甲型装置只供室内使用。"
    qs = ["适合什么环境？"]
    output = {
        "original": source,
        "questions": qs,
        "authorized_for_save": False,
        "selected_id": "noop",
        "candidates": [{"id": "noop", "text": source, "eligible": True, "scores": [0]}],
    }
    review = review_pair(source, source, qs)
    event = review_event(output, review, at=AT)
    assert (
        event["observed_gain"] is None
        and not event["training"]
        and not event["authorized_for_save"]
    )
    with pytest.raises(ValueError):
        review_event(output, review | {"approval": True}, at=AT)
    with pytest.raises(ValueError):
        review_event(output | {"questions": ["能否用于室外？"]}, review, at=AT)


def test_public_rollbacks_and_credit():
    def read(name):
        p = (
            Path(__file__).resolve().parents[2]
            / "research/review/engine-v4"
            / ("v4-" + name + ".csv")
        )
        with p.open(encoding="utf-8-sig", newline="") as f:
            return list(csv.DictReader(f))

    versions = read("versions")
    assert versions[0] == versions[-1]
    if float(versions[1]["mae"]) > float(versions[0]["mae"]):
        assert versions[2] == versions[0]
    for r in read("credit"):
        assert float(r["phi_a"]) + float(r["phi_b"]) == pytest.approx(float(r["joint"]))
        assert r["training"] == "False"
    cases = {r["scenario"]: r["state"] for r in read("lifecycle")}
    assert cases["cross_a"] == "SHADOW" and cases["cross_b"] == "HOLD"
    assert all(
        cases[k] == "HOLD"
        for k in (
            "model_change",
            "consent_lost",
            "evidence_expired",
            "negative_shift",
            "paused",
        )
    )
