"""Eligibility is checked before fitting. Studio never trains on a live or archived article."""

from collections import Counter
from datetime import UTC, datetime
from math import isfinite
from random import Random
from statistics import mean

from geo.build_learning import build_snapshot, compare, discover, train, training_rows
from geo.build_learning.research import predict, replay_model
from geo.build_learning.warehouse import checksum, stamp
from geo.build_strategy import execute, fingerprint
from geo.strategies.predicates import Signal, evaluate, field_registry


def qualification(event, now):
    r = event
    reasons = []
    if r.get("authorized") is not True or r.get("revoked"):
        reasons.append("CONSENT")
    if r.get("verdict") != "PASS":
        reasons.append("VERIFICATION")
    actual = r.get("actual")
    if type(actual) not in (float, int) or not isfinite(actual):
        reasons.append("OUTCOME")
    if not all(
        r.get(k)
        for k in (
            "article_id",
            "version_id",
            "execution_id",
            "experiment_id",
            "query_ids",
            "features",
        )
    ):
        reasons.append("LINEAGE")
    try:
        if (
            not stamp(r["features_at"])
            <= stamp(r["decision_time"])
            <= stamp(r["feedback_time"])
            <= now
        ):
            reasons.append("FUTURE")
    except (KeyError, ValueError, TypeError):
        reasons.append("TIME_UNVERIFIED")
    if not (
        r.get("tier") in {"T2", "T3"}
        and r.get("published") is True
        and r.get("human_approved") is True
    ):
        reasons.append("LABEL_AUTHORITY")
    p = r.get("propensity")
    causal = list(reasons)
    if (
        type(p) not in (int, float)
        or not 0 < p <= 1
        or not r.get("preregistration")
        or r.get("mechanism") != "randomized_experiment"
    ):
        causal.append("NO_PROPENSITY")
    return {
        "screen": reasons,
        "causal_screen": causal,
        "usage": "DESCRIPTIVE_ONLY",
        "training": False,
        "causal": False,
        "business_settlement": None,
    }


def feedback(store, space):
    now = datetime.now(UTC)
    result = []
    seen = set()
    for row in store.read(space, "flow_feedback"):
        event = row["body"]
        check = qualification(event, now)
        identity = event.get("execution_id")
        if identity in seen and identity:
            check["screen"].append("DUPLICATE_EXECUTION")
            check["causal_screen"].append("DUPLICATE_EXECUTION")
        seen.add(identity)
        keys = (
            "article_id",
            "version_id",
            "execution_id",
            "experiment_id",
            "query_ids",
            "strategy_ids",
            "decision_time",
            "feedback_time",
            "prediction",
            "actual",
            "local_delta",
            "verdict",
            "propensity",
            "action",
        )
        result.append(
            {k: event.get(k) for k in keys}
            | check
            | (
                {"local_decision": event["local_decision"]}
                if "local_decision" in event
                else {}
            )
            | {
                "source_hash": checksum(event),
                "feature_snapshot": checksum(event.get("features")),
                "feedback_record": row["name"],
                "revision": row["revision"],
            }
        )
    return result


def simulate(seed, space):
    """The training features are counts known at decision time, never later labels."""
    rng = Random(seed)
    events = []
    for i in range(36):
        family = f"sim-{i}"
        day = f"2026-{i // 12 + 1:02d}-{1 + i % 12:02d}"
        queries = 1 + i % 4
        for j in range(1, 5):
            # A synthetic benefit peaks near one strategy per query.
            actual = int(abs(j - queries) <= rng.choice([0, 1]))
            features = {"queries": queries, "strategies": j}
            events.append(
                {
                    "article_id": family,
                    "version_id": "1",
                    "execution_id": f"{family}/{j}",
                    "experiment_id": f"simulation-{seed}",
                    "query_ids": [f"q{k}" for k in range(queries)],
                    "features": features,
                    "features_at": day + "T00:00:00Z",
                    "decision_time": day + "T00:00:01Z",
                    "feedback_time": day + "T00:10:00Z",
                    "verdict": "PASS",
                    "propensity": None,
                    "prediction": 1 - abs(j - queries) / 4,
                    "actual": actual,
                    "failure": "跨页参数列错位" if j == 4 and i % 3 == 0 else None,
                }
            )
    rows = [
        {
            "id": e["execution_id"],
            "features": [e["features"]["queries"], e["features"]["strategies"]],
            "space": space,
            "query_id": "joint",
            "features_at": e["features_at"],
            "decided_at": e["decision_time"],
            "available_at": e["feedback_time"],
            "source_id": e["article_id"],
            "source_version": "1",
            "root_family_id": e["article_id"],
            "reward_kind": "SYNTHETIC",
            "origin": "SYNTHETIC",
            "feature_version": "lab2-counts-v1",
            "consent_allow_training": True,
            "self_origin_flag": False,
            "mechanism": "deterministic_rule",
            "reward": e["actual"],
            "exploration_prob": None,
            "intent": "comparison",
            "compatible_parent": "STR_CORE_0004",
            "failure": e["failure"],
            "prediction": e["prediction"],
        }
        for e in events
    ]
    return build_snapshot(
        rows,
        space=space,
        train_until="2026-02-01T00:00:00Z",
        dev_until="2026-03-01T00:00:00Z",
        as_of="2026-04-01T00:00:00Z",
    )


def counterexamples(candidate):
    """Run against the parent operation and the generated child DSL, never enable a strategy."""
    example = "| 品类 | 数量 |\n| --- | --- |\n| 文具 | 8 |\n| ↑ | 9 |"
    article = example + "\n\n" + "参数表来自登记册，按批次检查品类和数量。" * 12
    action = "OP_04D"
    if action not in candidate["operation_ids"]:
        raise ValueError("表格操作不属于父策略")
    base = {
        "text": article,
        "tenant": "simulation",
        "version": fingerprint(article),
        "target": example,
        "frozen": [],
    }
    results = {}
    for name, patch in (
        ("CONTROL", {}),
        ("FROZEN", {"frozen": [[0, len(example)]]}),
        ("CONSENT_REVOKED", {"signals": {"revoked": True}}),
        ("DISPUTED", {"signals": {"conflict": "DISPUTED"}}),
    ):
        reply = execute(action, base | patch)
        results[name] = {
            "input": patch,
            "changed": reply["changed"],
            "reason": reply["reason"],
            "check": reply["changed"]
            if name == "CONTROL"
            else not reply["changed"] and reply["text"] == article,
        }
    predicate = candidate["definition"]["conditions"]["applicable_all"][-1]
    for intent, want in (("howto", "FALSE"), ("comparison", "TRUE")):
        truth = evaluate(
            predicate, {"query.intent_type": Signal(intent)}, field_registry(), []
        )
        results[intent] = {"truth": str(truth), "check": truth == want}
    return {
        "cases": results,
        "passed": all(r["check"] for r in results.values()),
        "example": example,
        "parent_action": action,
        "holdout_effect": None,
    }


def run_learning(store, job, pulse):
    space = job["space"]
    payload = job["payload"]
    if checksum(feedback(store, space)) != payload["feedback_stamp"]:
        raise ValueError("反馈版本改变，请重新建立快照")
    pulse({"done": 0, "total": 4, "phase": "资格复核"})
    data = simulate(payload["seed"], space)
    pulse({"done": 1, "total": 4, "phase": "隔离训练"})
    models = [
        train(data, "SYNTHETIC", a) for a in ("GBDT", "LINEAR", "LOGISTIC", "LTR")
    ]
    for m in models:
        if replay_model(m, data) != m["metrics"]:
            raise ValueError("模型回放不一致")
    ranking = compare(models[:3])
    test = training_rows(data, "SYNTHETIC", "test")
    heldout = next(m for m in models if m["run_id"] == ranking[0]["run_id"])
    pulse({"done": 2, "total": 4, "phase": "影子评分"})
    predictions = [
        {
            "id": r["id"],
            "prediction": r["prediction"],
            "actual": r["reward"],
            "shadow": float(v),
        }
        for r, v in zip(test, predict(heldout, test), strict=True)
    ]
    shadow = {
        "selected": heldout["run_id"],
        "model": heldout["algorithm"],
        "set": "synthetic_test",
        "predictions": predictions,
        "mse": {
            k: mean((r[k] - r["actual"]) ** 2 for r in predictions)
            for k in ("prediction", "shadow")
        },
    }
    pulse({"done": 3, "total": 4, "phase": "发现与反例"})
    candidates = discover(training_rows(data, "SYNTHETIC"))
    for c in candidates:
        c["checks"] = counterexamples(c)
    pulse({"done": 4, "total": 4, "phase": "隔离待审"})
    return {
        "source": "SYNTHETIC",
        "quality": data["quality"],
        "dataset_version": data["dataset_version"],
        "records": data["rows"],
        "models": models,
        "comparison": ranking,
        "ranking": compare(models[3:]),
        "shadow": shadow,
        "quarantine": candidates,
        "production": False,
        "business_training_rows": 0,
        "screen": dict(
            Counter(code for item in payload["feedback"] for code in item["screen"])
        ),
    }
