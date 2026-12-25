"""Event, quarantine and counterfactual-eligibility tests with entirely local inputs."""

from copy import deepcopy
from datetime import UTC, datetime, timedelta
from uuid import UUID

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from geo.build_lifecycle import event_hash, profiles
from geo.domain.state_machines import StrategyLifecycle as S
from geo.studio.flow import digest
from geo.studio.monitor7 import (
    SYNTHETIC,
    apply_monitor,
    create_monitor,
    estimate_policy,
    install,
    replay_monitor,
    scheduled,
    summary,
)
from geo.studio.store import Conflict

T = datetime(2026, 1, 1, tzinfo=UTC)
SID = "STR_CORE_0002"


def seed(space="p", platform="甲", source="set-A"):
    fields = {
        "platform": platform,
        "industry": "教育",
        "model": "local.1",
        "product": "release.1",
        "version": "1.0.0",
    }
    key = digest(space, SID, fields)
    profile = profiles(key, T)[1]
    profile.update(model_version=fields["model"], platform_version=fields["product"])
    return key, {"fields": fields, "profile": profile, "sources": [source]}


def initial(**kw):
    key, body = seed(**kw)
    return create_monitor(kw.get("space", "p"), key, body, half_life_days=2)


def batch(state, values, *, name="a", at=T, days=10):
    return {
        "type": "sample",
        "origin": "SYNTHETIC",
        "source": SYNTHETIC,
        "id": name,
        "scope": state["initial"]["key"],
        "gains": values,
        "available_at": at.isoformat(),
        "expires_at": (at + timedelta(days=days)).isoformat(),
    }


def approve(state, event, at, **extra):
    p = state["profile"]
    approval_id = str(UUID(int=len(p["history"]) + 1))
    e = {**event, "actor": "tester", "reason": "synthetic", "approval_id": approval_id}
    approval = {
        "id": approval_id,
        "status": p["status"],
        "scope": p["scope"],
        "strategy_id": p["strategy_id"],
        "version": p["version"],
        "event_hash": event_hash(e),
        "approver": "second",
        "project_verified": True,
        "approved_at": at.isoformat(),
        "expires_at": (at + timedelta(days=1)).isoformat(),
        **extra,
    }
    return apply_monitor(state, e, at=at, resolve=lambda _: approval)


def test_half_life_ttl_immutable_audit_and_replay():
    s = initial()
    frozen = deepcopy(s)
    first = batch(s, [1, 1], days=3)
    a = apply_monitor(s, first, at=T)
    assert s == frozen
    b = apply_monitor(
        a,
        batch(s, [0], name="b", at=T + timedelta(days=2), days=4),
        at=T + timedelta(days=2),
    )
    report = summary(b)
    assert report["active_n"] == 3 and report["decayed_mass"] == 2
    assert report["weighted_gain"] == 0.5 and report["effective_n"] == pytest.approx(
        4 / 1.5
    )
    part = apply_monitor(b, {"type": "scan"}, at=T + timedelta(days=3))
    assert part["statistics"]["active_n"] == 1
    end = apply_monitor(part, {"type": "scan"}, at=T + timedelta(days=6))
    assert end["statistics"]["weighted_gain"] is None
    assert end["profile"]["pause_reason"] == "RESEARCH_EVIDENCE_EXPIRED"
    assert replay_monitor(end) == end
    for alter in ("history", "projection", "origin"):
        changed = deepcopy(end)
        if alter == "history":
            changed["events"][0]["event"]["gains"][0] = 0.1
        elif alter == "projection":
            changed["profile"]["paused"] = False
        else:
            changed["initial"]["fields"]["platform"] = "不同平台"
        with pytest.raises(ValueError):
            replay_monitor(changed)


def test_scopes_globally_bound_consent_is_sticky_and_never_becomes_a_training_label():
    a, b = initial(), initial(platform="乙")
    event = {
        **batch(a, [0.2]),
        "origin": "RESEARCH_OBSERVATION",
        "source": "set-A",
        "verified": True,
        "authorized": True,
    }
    for patch in (
        {"scope": b["initial"]["key"]},
        {"verified": False},
        {"authorized": False},
        {"source": "set-B"},
        {"gains": [None]},
        {"available_at": (T + timedelta(hours=1)).isoformat()},
    ):
        with pytest.raises(ValueError):
            apply_monitor(a, {**event, **patch}, at=T)
    key, body = seed()
    with pytest.raises(ValueError):
        create_monitor("another", key, body)
    seen = apply_monitor(a, event, at=T)
    with pytest.raises(ValueError):
        apply_monitor(seen, event, at=T)
    with pytest.raises(ValueError):
        apply_monitor(seen, batch(a, [1], name="mixed"), at=T)
    revoked = apply_monitor(seen, {"type": "revoke", "source": "set-A"}, at=T)
    assert revoked["profile"]["paused"] and not b["profile"]["paused"]
    assert revoked["statistics"]["active_n"] == 0
    assert (
        revoked["profile"]["sample_size"] == 0
        and not revoked["profile"]["eligible_experiments"]
    )
    with pytest.raises(ValueError):
        apply_monitor(revoked, {**event, "id": "b"}, at=T)
    with pytest.raises(ValueError):
        approve(revoked, {"type": "resume"}, T + timedelta(days=8), reverified=True)


def test_detector_window_negative_streak_duplicate_tickets_and_cooldown():
    s = initial()
    a = apply_monitor(s, batch(s, [0.02, -0.02] * 10 + [-1.0] * 20, days=100), at=T)
    assert len(summary(a)["detectors"]) == 7 and a["profile"]["paused"]
    assert "DRIFT_REVIEW" in a["profile"]["alerts"]
    same = apply_monitor(a, {"type": "scan"}, at=T + timedelta(hours=1))
    assert len(same["profile"]["tickets"]) == len(a["profile"]["tickets"])
    with pytest.raises(ValueError, match="漂移"):
        approve(same, {"type": "resume"}, T + timedelta(days=8), reverified=True)
    fixed = apply_monitor(
        same,
        batch(
            a, [0.02, -0.02] * 40, name="recheck", at=T + timedelta(days=1), days=100
        ),
        at=T + timedelta(days=1),
    )
    with pytest.raises(ValueError):
        approve(fixed, {"type": "resume"}, T + timedelta(days=2), reverified=True)
    with pytest.raises(ValueError):
        apply_monitor(
            fixed,
            {"type": "resume", "actor": "ui", "reason": "self"},
            at=T + timedelta(days=8),
        )
    resumed = approve(fixed, {"type": "resume"}, T + timedelta(days=8), reverified=True)
    assert (
        not resumed["profile"]["paused"]
        and not resumed["profile"]["production_enabled"]
    )
    assert replay_monitor(resumed) == resumed
    constant = apply_monitor(s, batch(s, [1.0] * 40), at=T)
    assert (
        summary(constant)["drift_status"] == "CONSTANT_BASELINE"
        and not summary(constant)["detectors"]
    )


def test_retirement_is_terminal_and_signed_review_never_promotes_to_live():
    a = approve(
        initial(), {"type": "transition", "target": S.S3_NOVELTY_AUDIT.value}, T
    )
    end = approve(a, {"type": "transition", "target": S.S12_RETIRED_NEGATIVE.value}, T)
    assert summary(end)["recommendation"] == "RETIRED" and replay_monitor(end) == end
    for event in (
        {"type": "scan"},
        {"type": "resume"},
        {"type": "transition", "target": S.S8_PRODUCTION.value},
    ):
        with pytest.raises(ValueError):
            apply_monitor(end, event, at=T)
    with pytest.raises(ValueError, match="线上阶段"):
        approve(a, {"type": "transition", "target": S.S8_PRODUCTION.value}, T)


def logged(i):
    return {
        "space": "p",
        "scope": "s",
        "id": str(i),
        "family": str(i),
        "source_id": "kb",
        "authorized": True,
        "consent_until": (T + timedelta(days=1)).isoformat(),
        "verdict": "PASS",
        "features_at": T.isoformat(),
        "decision_time": T.isoformat(),
        "feedback_time": T.isoformat(),
        "experiment_id": "study-A",
        "policy_version": "v1",
        "origin": "SYNTHETIC",
        "action": i % 2,
        "mechanism": "randomized_experiment",
        "logging": [0.5, 0.5],
        "target": [0.25, 0.75],
        "estimates": [0, 1],
        "exploration_prob": 0.5,
        "reward": i % 2,
        "out_of_fold": True,
    }


def test_off_policy_estimates_require_whole_authorized_and_supported_cohort():
    data = [logged(i) for i in range(24)]
    opts = {"space": "p", "scope": "s", "at": T}
    result = estimate_policy(data, **opts)
    assert result["scores"] == {
        "IPS": 0.75,
        "SNIPS": 0.75,
        "DR": 0.75,
        "ESS": pytest.approx(19.2),
    }
    assert (
        result["dr_contrast"] == 1
        and not result["training"]
        and result["settlement"] is None
    )
    for patch in (
        {"space": "q"},
        {"scope": "x"},
        {"consent_until": T.isoformat()},
        {"authorized": False},
        {"verdict": "BLOCKED"},
        {"out_of_fold": False},
        {"logging": [1.0, 0.0], "exploration_prob": 1},
        {"exploration_prob": None},
        {"reward": None},
        {"policy_version": "v2"},
        {"features_at": (T + timedelta(seconds=1)).isoformat()},
        {"origin": "OBSERVED_RANDOMIZED"},
    ):
        with pytest.raises(ValueError):
            estimate_policy([{**data[0], **patch}, *data[1:]], **opts)
    with pytest.raises(ValueError):
        estimate_policy(data, **opts, revoked=["kb"])
    with pytest.raises(ValueError):
        estimate_policy(data + data, **opts)


class Memory:
    def __init__(self):
        self.rows = {}
        self.history = []

    def read(self, space, kind, name=None, history=False):
        if history:
            return [
                deepcopy(row)
                for (s, k, n), row in self.history
                if s == space and k == kind and name in (None, n)
            ]
        return [
            deepcopy(v)
            for (s, k, n), v in self.rows.items()
            if s == space and k == kind and name in (None, n)
        ]

    def save(self, space, kind, name, body, base):
        key = space, kind, name
        if self.rows.get(key, {}).get("revision", 0) != base:
            raise Conflict("stale")
        self.rows[key] = {"name": name, "body": deepcopy(body), "revision": base + 1}
        self.history.append((key, deepcopy(self.rows[key])))
        return base + 1


def test_api_blocks_self_approval_and_scheduler_is_scoped_and_idempotent():
    store = Memory()
    store.save("_", "project", "p", {}, 0)
    key, body = seed()
    other, other_body = seed(platform="乙", source="set-B")
    store.save("p", "scope2", key, body, 0)
    store.save("p", "scope2", other, other_body, 0)
    app = FastAPI()
    install(app, store)
    with TestClient(app) as client:

        def post(action, base, **fields):
            result = client.post(
                "/api/monitor7",
                json={
                    "space": "p",
                    "key": key,
                    "base": base,
                    "action": action,
                    **fields,
                },
            )
            assert result.status_code == 200
            return result.json()

        assert post("create", 0)["revision"] == 1
        post("create", 0, key=other)
        new = post("sample", 1, id="demo", gains=[-1, -1, -1])
        assert new["paused"] and new["origin"] == "SYNTHETIC"
        assert post("replay", 2)["replayed"]
        with pytest.raises(ValueError):
            post("resume", 2)
        with pytest.raises(Conflict):
            post("pause", 1, reason="stale")
        row = post(
            "review",
            2,
            ticket=new["tickets"][-1]["id"],
            reason="核实",
            decision="accept",
        )
        assert row["paused"] and not row["production"]
        future = datetime.now(UTC) + timedelta(hours=2)
        assert len(scheduled(store, "p", future)) == 2
        assert not scheduled(store, "p", future)
        assert len(scheduled(store, "p", future, revoked="set-A")) == 1
        assert not scheduled(store, "p", future, revoked="set-A")
        results = client.get("/api/monitor7", params={"space": "p"}).json()["monitors"]
        assert [r["revoked_n"] for r in results] == [1, 0]
    assert store.read("p", "scope2", key)[0]["body"] == body


def test_sample_expiration_by_scope_and_unmatched_propensity_are_detected():
    key, body = seed()
    body["profile"]["consent_until"] = (T + timedelta(hours=2)).isoformat()
    s = create_monitor("p", key, body)
    s = apply_monitor(s, batch(s, [0.2]), at=T)
    expired = apply_monitor(s, {"type": "scan"}, at=T + timedelta(hours=2))
    assert expired["profile"]["paused"] and expired["statistics"]["active_n"] == 0
    assert "CONSENT_EXPIRED" in expired["profile"]["alerts"]
    with pytest.raises(ValueError):
        apply_monitor(
            expired, batch(expired, [0.3], name="next"), at=T + timedelta(hours=3)
        )
    row = {**logged(0), "logging": [0.999, 0.001], "exploration_prob": 0.999}
    with pytest.raises(ValueError, match="倾向支持"):
        estimate_policy([row], space="p", scope="s", at=T)
    observed = {
        **logged(0),
        "origin": "OBSERVED_RANDOMIZED",
        "article_id": "a",
        "version_id": "v",
        "execution_id": "g",
        "query_ids": ["q"],
        "features": [1.0],
        "tier": "T3",
        "published": True,
        "human_approved": True,
        "verified_l3": True,
        "actual": 0,
        "propensity": 0.5,
        "preregistration": "plan",
    }
    score = estimate_policy([observed], space="p", scope="s", at=T)
    assert score["low_support"] and "dr_contrast" not in score
    with pytest.raises(ValueError):
        estimate_policy([{**observed, "propensity": 0.3}], space="p", scope="s", at=T)


def test_scheduler_cannot_resurrect_revoked_source_with_new_revision():
    store = Memory()
    key, body = seed()
    monitor = create_monitor("p", key, body)
    store.save("p", "monitor7", key, monitor, 0)
    store.save("p", "knowledge", "item", {"source": "set-A", "revoked": True}, 0)
    store.save("p", "knowledge", "item", {"source": "set-A", "revoked": False}, 1)
    scheduled(store, "p", T + timedelta(hours=1))
    row = store.read("p", "monitor7", key)[0]["body"]
    assert "set-A" in row["revoked"] and row["profile"]["paused"]
