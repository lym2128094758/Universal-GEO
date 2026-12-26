"""Independent checks over the frozen graph, a synthetic resolver and time windows."""

import json
from copy import deepcopy
from math import sqrt
from uuid import UUID

import pytest

from geo.build_lifecycle import (
    apply_event,
    event_hash,
    profiles,
    register,
    replay,
    schedule,
)
from geo.build_lifecycle.drift import benchmark, ks, monitor, psi
from geo.domain.state_machines import TRANSITIONS
from geo.domain.state_machines import StrategyLifecycle as S
from geo.strategies.loader import load_seed

SEED = profiles("test", "2026-01-01T00:00:00Z")
DAY = "2026-01-02T00:00:00Z"


def approve(p, kind, auth=None, **kwargs):
    event = {
        "type": kind,
        "actor": "researcher",
        "reason": "synthetic",
        "at": DAY,
        **kwargs,
    }
    identifier = str(UUID(int=len(p["history"]) + 1))
    event["approval_id"] = identifier
    approval = {
        "id": identifier,
        "scope": p["scope"],
        "strategy_id": p["strategy_id"],
        "version": p["version"],
        "status": p["status"],
        "approver": "second",
        "approved_at": DAY,
        "expires_at": "2027-01-01T00:00:00Z",
        "event_hash": event_hash(event),
        "project_verified": True,
        "evidence_level": "E4",
        **(auth or {}),
    }
    return apply_event(p, event, resolve=lambda _: approval)


def test_frozen_graph_all_edges_including_dormancy_and_terminal_state():
    states = list(S)
    evidence = {
        "evidence": {
            k: str(UUID(int=i))
            for i, k in enumerate(
                (
                    "l1_result_id",
                    "l2_result_id",
                    "l3_result_id",
                    "l3_preregistration_id",
                    "l3_confirmation_id",
                    "replication_id",
                    "reverification_id",
                ),
                1,
            )
        }
    }
    assert len(SEED) == 18 and all(p["status"] == states[2] for p in SEED)
    assert all(
        not p["production_enabled"] and p["evidence_level"] is None for p in SEED
    )
    checked = 0
    for current, edges in TRANSITIONS.items():
        for nxt in states:
            p = {**SEED[0], "status": current.value}
            if nxt in edges:
                out = approve(
                    p,
                    "transition",
                    evidence,
                    target=nxt.value,
                    definition=load_seed().cards[p["strategy_id"]]["definition"],
                )
                assert out["status"] == nxt and not out["production_enabled"]
                checked += 1
            else:
                with pytest.raises(ValueError):
                    approve(p, "transition", evidence, target=nxt.value)
    assert checked == sum(map(len, TRANSITIONS.values()))
    with pytest.raises(ValueError):
        approve(SEED[-1], "transition", target=states[3].value)
    with pytest.raises(ValueError):
        approve(
            {**SEED[0], "status": states[11].value},
            "transition",
            {"evidence": {"replication_id": str(UUID(int=99))}},
            target=states[8].value,
        )
    with pytest.raises(ValueError):
        approve(
            {**SEED[0], "status": states[7].value},
            "transition",
            {**evidence, "evidence_level": "E3"},
            target=states[8].value,
        )


def test_new_dsl_and_observation_need_version_approval_and_time():
    p = register("STR_DISC_0111", "候选", "1.0.0", "test", DAY)
    origin = deepcopy(p)
    p = approve(p, "transition", target=S.S1_HYPOTHESIS.value)
    d = {
        **load_seed().cards["STR_CORE_0001"]["definition"],
        "strategy_id": p["strategy_id"],
    }
    for definition in ({"bad": 1}, {**d, "version": "1.0.1"}):
        with pytest.raises(ValueError):
            approve(
                p,
                "transition",
                target=S.S2_CANDIDATE_DSL.value,
                definition=definition,
                compatible_parent="STR_CORE_0001",
                operation_ids=["OP_01A"],
            )
    p = approve(
        p,
        "transition",
        target=S.S2_CANDIDATE_DSL.value,
        definition=d,
        compatible_parent="STR_CORE_0001",
        operation_ids=["OP_01A"],
    )
    p = approve(p, "transition", target=S.S3_NOVELTY_AUDIT.value)
    p = approve(p, "qualify", level="L1")
    e = {
        "type": "observe",
        "actor": "researcher",
        "n": 12,
        "interval": [-1, 1],
        "level": "L1",
        "settled": True,
        "available_at": DAY,
        "at": DAY,
        "gain": -0.1,
        "risk": 0.12,
        "cost": 25,
        "experiment_id": "test",
    }
    with pytest.raises(ValueError):
        apply_event(p, {**e, "available_at": "2027-01-01T00:00:00Z"})
    for index in range(3):
        p = apply_event(p, {**e, "experiment_id": str(index)})
    p = apply_event(p, {"type": "scan", "at": DAY})
    assert p["sample_size"] == 36 and "NEGATIVE_STREAK" in p["alerts"]
    assert p["evidence_level"] is None
    p = approve(p, "revise", new_version="1.0.1")
    assert (
        p["versions"][0]["sample_size"] == 36
        and not p["sample_size"]
        and not p["dsl_valid"]
    )
    assert replay(origin, json.loads(json.dumps(p["history"]))) == p


def test_scan_is_scope_bound_and_review_never_promotes():
    p = SEED[0]
    event = {
        "type": "scan",
        "fact_risk": True,
        "error_counts": [[1, 100], [15, 100]],
        "industry_shift": True,
        "intent_shift": True,
        "at": DAY,
    }
    with pytest.raises(ValueError):
        apply_event(p, {**event, "scope": "other"})
    first = apply_event(p, event)
    second = apply_event(first, event)
    assert second["paused"] and second["status"] == p["status"]
    assert {"FACT_RISK", "INDUSTRY_SHIFT", "INTENT_SHIFT", "ERROR_RATE_UP"} <= set(
        second["alerts"]
    )
    assert len(second["tickets"]) == len(first["tickets"])
    assert not p["tickets"]
    ticket = second["tickets"][0]["ticket_id"]
    review = {
        "type": "review",
        "actor": "reviewer",
        "decision": "accept",
        "ticket_id": ticket,
        "reason": "verify",
        "at": DAY,
    }
    out = apply_event(second, review)
    assert out["paused"] and out["status"] == p["status"]
    with pytest.raises(ValueError):
        apply_event(out, review)
    altered = deepcopy(out["history"])
    altered[0]["actor"] = "tampered"
    with pytest.raises(ValueError):
        replay(p, altered)
    with pytest.raises(ValueError):
        approve(out, "resume", {"reverified": True})
    resumed = approve(out, "resume", {"reverified": True}, at="2026-01-10T00:00:00Z")
    assert not resumed["paused"] and resumed["status"] == p["status"]
    assert replay(p, resumed["history"], until=DAY) == out


def test_policy_separates_ttl_and_review_from_platform_incidents():
    p = approve(
        SEED[1],
        "policy",
        valid_from=DAY,
        valid_until="2026-01-03T00:00:00Z",
        model_version="m1",
        platform_version="p1",
        available_scope=["edu", "finance"],
    )
    p = apply_event(
        p,
        {
            "type": "narrow",
            "actor": "researcher",
            "at": DAY,
            "reason": "reduce",
            "available_scope": ["edu"],
        },
    )
    p = apply_event(
        p,
        {
            "type": "scan",
            "at": DAY,
            "platform_unavailable": True,
            "model_version": "m2",
            "platform_version": "p2",
            "intent_shift": True,
        },
    )
    assert {
        "MODEL_VERSION_CHANGED",
        "PLATFORM_VERSION_CHANGED",
        "OBSERVATION_SUSPENDED",
    } <= set(p["alerts"])
    assert "INTENT_SHIFT" not in p["alerts"] and not p["paused"]
    p = apply_event(
        p, {"type": "scan", "at": "2026-01-03T00:00:00Z", "evidence_revoked": True}
    )
    assert p["paused"] and {"EVIDENCE_REVOKED", "TTL_EXPIRED"} <= set(p["alerts"])
    with pytest.raises(ValueError):
        approve(p, "resume", {"reverified": True}, at="2026-01-12T00:00:00Z")


def test_approvals_are_bound_to_version_actor_and_independent_lookup():
    p = SEED[2]
    with pytest.raises(ValueError):
        apply_event(
            p,
            {
                "type": "transition",
                "at": DAY,
                "actor": "researcher",
                "reason": "go",
                "target": S.S3_NOVELTY_AUDIT.value,
                "approval_id": "fake",
            },
        )
    for wrong in (
        {"version": "2.0.0"},
        {"approver": "researcher"},
        {"scope": "other"},
        {"event_hash": "bad"},
        {"expires_at": DAY},
    ):
        with pytest.raises(ValueError):
            approve(p, "transition", wrong, target=S.S3_NOVELTY_AUDIT.value)


def test_monitor_against_known_distributions_and_seven_recoveries():
    assert psi([1, 2, 3], [1, 2, 3]) == 0
    assert ks([1, 2, 3], [4, 5, 6]) == pytest.approx(sqrt(1.5))
    baseline = [-1.0, 1.0] * 40
    for bad in ([1.0], [float("nan")] * 30):
        with pytest.raises(ValueError):
            monitor(baseline, bad)
    with pytest.raises(ValueError):
        monitor([1.0] * 30, baseline)
    trace = monitor(baseline, [4.0] * 30 + baseline)
    assert len(trace) == 7
    for method, row in trace.items():
        assert row["first"] is not None and row["first"] < 30 and row["recovered"], (
            method
        )
    assert trace["EWMA"]["first"] == 1 and trace["CUSUM"]["first"] == 1
    scores = benchmark(1, 2)
    assert scores == benchmark(1, 2) and len(scores) == 28


def test_scheduler_uses_bucket_and_scope():
    class Queue:
        def enqueue(self, space, job, body, key, priority):
            return space, job, key

    assert schedule(Queue(), "test", DAY) == schedule(
        Queue(), "test", "2026-01-02T00:30:00Z"
    )
    assert schedule(Queue(), "test", DAY) != schedule(Queue(), "other", DAY)


def test_drift_benchmark_counts_last_shifted_observation_and_excludes_neighbours(
    monkeypatch,
):
    from geo.build_lifecycle import drift

    def edges(reference, observed):
        return {
            key: {"alerts": [20, 60, 61], "recovered": False}
            for key in drift.THRESHOLDS
        }

    monkeypatch.setattr(drift, "monitor", edges)
    result = drift.benchmark(trials=1)
    shifted = [row for row in result if row["shift_sd"]]
    assert shifted and all(
        row["delay_mean"] == 39 and row["miss_rate"] == 0 for row in shifted
    )
