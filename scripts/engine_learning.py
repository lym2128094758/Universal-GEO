"""Incremental offline rehearsal over already observed research outcomes, never live approvals."""

import argparse
from collections import Counter
from datetime import UTC, datetime, timedelta
from pathlib import Path

from geo.build_lifecycle import profiles
from geo.studio.engine_feedback import reduce_ledger
from geo.studio.engine_shadow import load, predict
from scripts.engine_train import dataset, key, train
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash, freeze


def flags(events, asof):
    tickets = {}
    for event in reduce_ledger(events, asof):
        code = event["kind"]
        if code in {
            "过期",
            "平台版本变化",
            "负漂移",
            "授权撤销",
            "策略暂停",
            "复核争议",
        }:
            tickets.setdefault(
                (event["version"], code),
                {
                    "trigger": code,
                    "state": "HOLD_FOR_REVIEW",
                    "production_changed": False,
                },
            )
    return list(tickets.values())


def run(source, dest):
    rows = read(source / "snapshot.json")
    dest.mkdir(exist_ok=True, parents=True)
    order = sorted(
        {x["family"] for x in rows},
        key=lambda f: min(x["available_ns"] for x in rows if x["family"] == f),
    )
    groups = set(order[:70])
    reserve = set(order[85:])
    first = [x for x in rows if x["family"] in groups]
    extra = [x for x in rows if x["family"] not in groups | reserve]
    hold = [x for x in rows if x["family"] in reserve]
    if max(x["available_ns"] for x in first + extra) >= min(
        x["available_ns"] for x in hold
    ):
        raise ValueError("timeline overlap")
    db = dest / "updates.sqlite"
    a = dataset(db, first, max(x["available_ns"] for x in first))
    b = dataset(db, extra, max(x["available_ns"] for x in extra))
    if b != dataset(db, extra + extra, max(x["available_ns"] for x in extra)):
        raise ValueError("repeat")
    old, _ = train(a)
    new, _ = train(b)

    def err(obj):
        return sum(
            abs(predict(obj, x["features"], False)[0] - x["target"]) for x in hold
        ) / len(hold)

    # Exercise both loaders and score every reserved pair across an isolated switch.
    freeze(dest, {"old.json": old, "new.json": new})
    files = {
        key(obj): (dest / name, file_hash(dest / name))
        for obj, name in [(old, "old.json"), (new, "new.json")]
    }
    original = key(old)
    sandbox = {}

    def switch(identity):
        candidate = load(*files[identity])
        if key(candidate) != identity:
            raise ValueError("invalid model identity")
        predictions = [predict(candidate, x["features"], False) for x in hold]
        sandbox["active"] = identity
        return predictions

    before = switch(original)
    proposal = switch(key(new))
    restored = switch(original)
    if restored != before or before == proposal or sandbox["active"] != original:
        raise ValueError("rollback predictions")
    freeze(
        dest,
        {
            "rollback.json": {
                "models": [original, key(new), original],
                "predictions": [key(z) for z in (before, proposal, restored)],
                "tested_pairs": len(hold),
            }
        },
    )
    at = datetime(2026, 1, 10, tzinfo=UTC)
    issues = ["过期", "平台版本变化", "负漂移", "授权撤销", "策略暂停", "复核争议"]
    events = [
        {"id": str(i), "kind": k, "version": "fixture-v1", "at": at.isoformat()}
        for i, k in enumerate(issues)
    ]
    data = (
        events
        + events
        + [
            events[0]
            | {"id": "late", "kind": "late", "at": (at + timedelta(days=1)).isoformat()}
        ]
    )
    if len(reduce_ledger(data, at)) != 6:
        raise ValueError("future feedback")
    frozen = profiles("engine-shadow", at.isoformat())
    proof = {
        "early": len(a),
        "increment": len(b) - len(a),
        "untouched": len(hold),
        "families": [
            len(groups),
            len(order) - len(groups) - len(reserve),
            len(reserve),
        ],
        "mae_before": err(old),
        "mae_after": err(new),
        "rollback": sandbox["active"] == original,
        "production_updates": 0,
        "real_labels": 0,
        "prospective": False,
        "source": "retrospective timestamp replay",
        "fixture_alerts": flags(data, at),
        "active_states": dict(Counter(x["status"] for x in frozen)),
        "recommendation": "HUMAN_REVIEW_ONLY",
    }
    freeze(
        dest,
        {
            "report.json": proof,
            "snapshot-first.json": a,
            "snapshot-second.json": b,
            "old.json": old,
            "new.json": new,
            "sandbox.json": sandbox,
        },
    )
    return proof


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for k in ("source", "dest"):
        p.add_argument(k, type=Path)
    print(run(**vars(p.parse_args())))
