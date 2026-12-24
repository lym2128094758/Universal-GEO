"""Reproducible isolated monitoring, policy estimation and research rollback drill."""

import argparse
import json
import os
from datetime import UTC, datetime, timedelta
from pathlib import Path
from random import Random
from uuid import UUID, uuid4

from alembic import command
from alembic.config import Config
from fastapi import FastAPI
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url

from geo.build_learning import demo, synthetic
from geo.build_learning.research import ResearchRegistry, train
from geo.build_learning.warehouse import Repository, checksum
from geo.build_lifecycle import event_hash, profiles
from geo.domain.state_machines import StrategyLifecycle as S
from geo.infrastructure.db.session import create_db_engine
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
from geo.studio.research2 import construct
from geo.studio.store import Store

SEED = 20261225
SPACE = "monitor-synthetic"
T = datetime(2026, 1, 1, tzinfo=UTC)
SID = "STR_CORE_0002"


def sign(state, event, at, **attrs):
    """Synthetic resolver for this drill only."""
    p = state["profile"]
    key = str(UUID(int=len(p["history"]) + 1))
    req = {
        **event,
        "actor": "synthetic-operator",
        "reason": "offline drill",
        "approval_id": key,
    }
    approval = {
        "id": key,
        "status": p["status"],
        "scope": p["scope"],
        "strategy_id": p["strategy_id"],
        "version": p["version"],
        "event_hash": event_hash(req),
        "approver": "synthetic-second",
        "project_verified": True,
        "approved_at": at.isoformat(),
        "expires_at": (at + timedelta(days=1)).isoformat(),
        **attrs,
    }
    return apply_monitor(state, req, at=at, resolve=lambda _: approval)


def monitor():
    fields = {
        "platform": "甲",
        "industry": "教育",
        "model": "local.1",
        "product": "release.1",
        "version": "1.0.0",
    }
    key = digest(SPACE, SID, fields)
    p = profiles(key, T)[1]
    p.update(model_version=fields["model"], platform_version=fields["product"])
    state = create_monitor(
        SPACE, key, {"fields": fields, "profile": p}, half_life_days=2
    )
    stages = {}

    def add(state, name, gains, day):
        e = {
            "type": "sample",
            "origin": "SYNTHETIC",
            "source": SYNTHETIC,
            "id": name,
            "scope": key,
            "gains": gains,
            "available_at": (T + timedelta(days=day)).isoformat(),
            "expires_at": (T + timedelta(days=100)).isoformat(),
        }
        return apply_monitor(state, e, at=T + timedelta(days=day))

    state = add(state, "baseline", [0.02, -0.02] * 10, 0)
    stages["baseline"] = summary(state)
    state = add(state, "loss", [-1.0] * 20, 2)
    stages["quarantine"] = summary(state)
    assert state["profile"]["paused"] and "DRIFT_REVIEW" in state["profile"]["alerts"]
    for ticket in state["profile"]["tickets"]:
        state = apply_monitor(
            state,
            {
                "type": "review",
                "actor": "synthetic-reviewer",
                "ticket_id": ticket["id"],
                "decision": "accept",
                "reason": "offline drill",
            },
            at=T + timedelta(days=2),
        )
    state = add(state, "recheck", [0.02, -0.02] * 40, 3)
    state = sign(state, {"type": "resume"}, T + timedelta(days=10), reverified=True)
    stages["resumed"] = summary(state)
    assert not state["profile"]["paused"]
    state = sign(
        state,
        {"type": "transition", "target": S.S3_NOVELTY_AUDIT.value},
        T + timedelta(days=10),
    )
    state = sign(
        state,
        {"type": "transition", "target": S.S12_RETIRED_NEGATIVE.value},
        T + timedelta(days=10),
    )
    stages["retired"] = summary(state)
    assert replay_monitor(state) == state
    return {
        "stages": stages,
        "replay": "MATCH",
        "trace": state["events"],
        "production": False,
    }


def estimate():
    rng = Random(SEED)
    rows = []
    for i in range(160):
        a = rng.choice([0, 1])
        rows.append(
            {
                "space": SPACE,
                "scope": "test",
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
                "action": a,
                "mechanism": "randomized_experiment",
                "logging": [0.5, 0.5],
                "target": [0.25, 0.75],
                "estimates": [0.3, 0.6],
                "exploration_prob": 0.5,
                "reward": int(rng.random() < (0.3, 0.6)[a]),
                "out_of_fold": True,
            }
        )
    main = estimate_policy(rows, space=SPACE, scope="test", at=T)
    main["logging_digest"] = checksum(rows)
    main["known_simulated_value"] = 0.525
    main["known_simulated_contrast"] = 0.3
    return main


def registry(store):
    data = synthetic(SEED)
    repo = Repository(store, "synthetic")
    repo.save(data)
    registry = ResearchRegistry(repo)
    runs = [train(data, "SYNTHETIC", alg) for alg in ("LINEAR", "GBDT")]
    for model in runs:
        registry.record(model)
        registry.request(model["run_id"], "requester")
    revisions = []
    for i, run in enumerate([runs[0], runs[1], runs[0]]):
        key = run["run_id"]
        req = store.read("synthetic", "research_request", key)[0]["body"]
        evidence = checksum([req, i, i == 2])

        def resolve(role, evidence=evidence):
            return {
                "role": role,
                "actor": "synthetic-" + role,
                "decision": "approve",
                "digest": evidence,
            }

        revisions.append(
            registry.select(key, ["research", "compliance"], resolve, rollback=i == 2)
        )
    assert revisions == [1, 2, 3]
    repo.revoke(runs[0]["source_ids"][0], "synthetic withdrawal")
    blocked = 0
    for run in runs:
        try:
            repo.check_model(run)
        except ValueError as exc:
            if "revoked model" not in str(exc):
                raise
            blocked += 1
    assert blocked == 2
    return {
        "selection_revisions": revisions,
        "sequence": ["LINEAR", "GBDT", "LINEAR"],
        "rollback": True,
        "stale_runs_blocked": blocked,
        "production": False,
    }


def database():
    url = make_url(os.environ["GEO_TEST_ADMIN_DATABASE_URL"])
    if (
        url.host not in ("127.0.0.1", "localhost", "::1")
        or url.database != "postgres"
        or url.password is not None
    ):
        raise ValueError("Only a local integrated-auth test database is allowed")
    admin = create_db_engine(url)
    name = "geo_test_monitor7_" + uuid4().hex
    with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
        conn.exec_driver_sql(f"CREATE DATABASE {name}")
    engine = None
    try:
        ephemeral = url.set(database=name)
        os.environ["GEO_DATABASE_URL"] = str(ephemeral)
        engine = create_db_engine(ephemeral)
        command.upgrade(Config("alembic.ini"), "head")
        store = Store(engine)
        app = FastAPI()
        install(app, store)
        store.save("_", "project", SPACE, {"title": "synthetic"})
        keys = []
        with TestClient(app) as client:
            for platform in ("甲", "乙"):
                key, body = construct(
                    SPACE,
                    SID,
                    {
                        "platform": platform,
                        "industry": "教育",
                        "model": "local",
                        "product": "v1",
                        "article_type": "教程",
                        "intent": "比较",
                        "start": "2020-01-01",
                        "end": "2099-01-01",
                    },
                )
                body["sources"] = [platform]
                store.save(SPACE, "scope2", key, body)
                keys.append(key)
                response = client.post(
                    "/api/monitor7",
                    json={"space": SPACE, "key": key, "base": 0, "action": "create"},
                )
                assert response.status_code == 200
            at = datetime.now(UTC) + timedelta(hours=2)
            assert len(scheduled(store, SPACE, at)) == 2
            assert not scheduled(store, SPACE, at)
            store.save(
                SPACE, "knowledge", "synthetic", {"source": "甲", "revoked": True}
            )
            assert len(scheduled(store, SPACE, at)) == 1
            results = [store.read(SPACE, "monitor7", key)[0] for key in keys]
            assert [r["body"]["profile"]["paused"] for r in results] == [True, False]
            assert all(replay_monitor(r["body"]) == r["body"] for r in results)
            assert all(
                store.read(SPACE, "scope2", key)[0]["revision"] == 1 for key in keys
            )
        return {
            "scanned": 2,
            "same_hour_duplicate_scans": 0,
            "after_revocation": [r["revision"] for r in results],
            "unmodified_scope2": True,
            "replay": "MATCH",
            "registry": registry(store),
        }
    finally:
        if engine is not None:
            engine.dispose()
        with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as conn:
            conn.exec_driver_sql(f"DROP DATABASE {name}")
        admin.dispose()


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--temporary-db", action="store_true")
    args = parser.parse_args()
    result = {
        "origin": "SYNTHETIC",
        "approval": "SYNTHETIC_RESOLVER",
        "seed": SEED,
        "monitor": monitor(),
        "policy": estimate(),
        "learning": demo(SEED),
        "database": database() if args.temporary_db else "NOT_RUN",
    }
    args.directory.mkdir(parents=True, exist_ok=True)
    path = args.directory / "monitor7.json"
    content = json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    if path.exists() and path.read_text(encoding="utf8") != content:
        raise FileExistsError("请使用新的验收目录，原证据保留")
    path.write_text(content, encoding="utf8")
    print(result["monitor"]["replay"], result["policy"], result["database"])


if __name__ == "__main__":
    main()
