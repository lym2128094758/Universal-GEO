"""BT005 D12/D13. Historical model review and isolated feedback replay."""

import argparse
import csv
import json
from collections import defaultdict
from datetime import UTC, datetime, timedelta
from pathlib import Path
from uuid import UUID

from geo.domain.state_machines import (
    TRANSITIONS,
    S,
    TransitionEvidence,
    validate_transition,
)
from scripts.bt2_rank_audit import save, write
from scripts.bt4_gain_lifecycle import reactivation, rollback


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def model_decision(review):
    v3 = review / "engine-v3-c"
    bt4 = review / "core-breakthrough004"
    weak = table(v3 / "weak3.csv")
    methods = table(v3 / "M03.csv")
    fit = json.loads((v3 / "fit.json").read_bytes())
    errors = table(review / "engine-v4" / "v4-errors.csv")
    ranking = table(v3 / "parsed-ranking.csv")
    result = []

    def add(key, task, labels, comparison, decision, next_feedback, source):
        result.append(
            {
                "model_id": key,
                "task": task,
                "historical_data": True,
                "labels": labels,
                "comparison": comparison,
                "adequate_for_deployment": False,
                "new_independent_validation": False,
                "action": decision,
                "needed_feedback": next_feedback,
                "source": source,
                "new_training": False,
                "production_update": False,
            }
        )

    for key, task, feedback in (
        ("M01", "查询意图", "人工多标签与稀有意图"),
        ("M02", "文章问题诊断", "人工确认的编辑机会和事实风险"),
    ):
        rows = [r for r in weak if r["task"] == key]
        ((n, families),) = {(r["n"], r["groups"]) for r in rows}
        n_blank = sum(int(r["positive"]) == 0 for r in rows)
        n_missed = sum(
            int(r["positive"]) > 0 and int(r["predicted"]) == 0 for r in rows
        )
        add(
            key,
            task,
            f"{n} 条弱标签对象，{families} 族",
            f"{len(rows)} 类中 {n_blank} 类无正例，{n_missed} 类有正例却无预测",
            "ARCHIVE_NO_AUTOMATION",
            feedback,
            "engine-v3-c/weak3.csv",
        )
    policies = {}
    for policy in ("fixed_qa", "rule", "classifier", "ranker"):
        current = [r for r in methods if r["policy"] == policy]
        if len(current) != len({r["family"] for r in current}):
            raise ValueError("duplicate method choice")
        policies[policy] = sum(int(r["positive"]) for r in current)
    add(
        "M03",
        "策略适用",
        f"{len(current)} 族，有多种方法 {sum(int(r['methods']) > 1 for r in current)} 族",
        "正收益族数 " + " / ".join(f"{k} {v}" for k, v in policies.items()),
        "SHADOW_ONLY",
        "同族多种安全编辑的配对回答",
        "engine-v3-c/M03.csv",
    )
    maes = {r["model"]: float(r["mae"]) for r in errors}
    add(
        "M04",
        "回答与引用收益预测",
        f"{fit['families']} 族，{fit['rows'] - fit['arms']['ORIGINAL']} 改稿，双侧可解析 393，缺 78",
        f"V4 历史测试 {errors[0]['n']} 对 MAE，恒零 {maes['zero']:.5f}，M04 {maes['M04']:.5f}，Hurdle {maes['hurdle']:.5f}",
        "SHADOW_ONLY",
        "独立文章族的完整双侧回答和引用",
        "engine-v4/v4-errors.csv",
    )
    gains = {r["policy"]: float(r["gain"]) for r in ranking}
    add(
        "M05",
        "候选排序",
        f"原开发集 {fit['pairs']} 非平局对和 {fit['ties']} 平局对",
        f"可解析 {ranking[0]['n']} 族均值，简单规则 {gains['simple']:.5f}，短答 {gains['short']:.5f}，成对逻辑回归 {gains['pair_lr']:.5f}",
        "SHADOW_ONLY",
        "跨策略差异对、人工偏好和真实采用",
        "engine-v3-c/parsed-ranking.csv",
    )
    strict = {
        r["policy"]: int(r["strict"])
        for r in table(bt4 / "gain-value.csv")
        if r["cohort"] == "ALL" and r["baseline"] == "original"
    }
    validation = [
        r
        for r in table(bt4 / "gain-discrimination.csv")
        if r["cohort"] == "ALL" and r["model"] in {"visible_mean", "tree"}
    ]
    return {
        "models": result,
        "bt004_strict": strict,
        "bt004_discrimination": validation,
        "new_models": 0,
        "production_update": False,
    }


def feedback(rows, observed):
    seen = {}
    bodies = {}
    ledger = []
    for r in rows:
        if (
            r["production"] != "False"
            or r["dsl_executed"] != "0"
            or r["citation_delta"]
            or r["answer_delta"]
        ):
            raise ValueError("unexpected authority or endpoint")
        key = (r["family"], r["candidate"])
        if key in seen:
            if seen[key] != r:
                raise ValueError("conflicting replay")
            continue
        seen[key] = r
        body = (r["family"], r["body"])
        result = (r["primary_delta"], r["secondary_delta"], r["risk"])
        if bodies.setdefault(body, result) != result:
            raise ValueError("conflicting body evidence")
        for role in ("primary", "secondary"):
            gain = int(r[role + "_delta"])
            if gain not in {-1, 0, 1}:
                raise ValueError("invalid binary endpoint delta")
            ledger.append(
                {
                    "family": r["family"],
                    "article_type": "historical_reference_article",
                    "body": r["body"],
                    "candidate": r["candidate"],
                    "question": role,
                    "mechanism": r["mechanism"],
                    "strategy_ref": r["strategy_ref"],
                    "operation_ref": r["operation_ref"],
                    "editor_version": r["edit_version"],
                    "dsl_executed": False,
                    "execution_model": "deterministic",
                    "environment": "GE02-paragraph256-single-v1",
                    "actual_edit": r["changed"],
                    "fact_risk": r["risk"],
                    "gate": r["gate"],
                    "anchor_delta": gain,
                    "answer_delta": None,
                    "citation_delta": None,
                    "observed_at": observed,
                    "authorization": "LOCAL_RESEARCH_ONLY",
                    "design": "paired_replay",
                    "credibility": "visible_proxy",
                    "production_update": False,
                }
            )
    return ledger


def aggregate(ledger):
    groups = defaultdict(dict)
    for r in ledger:
        group = groups[
            r["strategy_ref"], r["operation_ref"], r["mechanism"], r["editor_version"]
        ]
        key = r["family"], r["body"], r["question"]
        if group.setdefault(key, r["anchor_delta"]) != r["anchor_delta"]:
            raise ValueError("conflicting gain")
    result = []
    for (strategy, operation, mechanism, version), group in sorted(groups.items()):
        gains = list(group.values())
        result.append(
            {
                "strategy_ref": strategy,
                "operation_ref": operation,
                "mechanism": mechanism,
                "editor_version": version,
                "families": len({k[0] for k in group}),
                "bodies": len({k[:2] for k in group}),
                "questions": len(group),
                "up": gains.count(1),
                "down": gains.count(-1),
                "tie": gains.count(0),
                "formal_state": None,
                "recommendation": "REVIEW_PROXY_LOSS"
                if -1 in gains
                else "COLLECT_OUTCOMES",
                "production_update": False,
            }
        )
    return result


def monitor(observed, now, old_version, new_version, events, *, incident=False, ttl=30):
    if now < observed or ttl <= 0 or any(v not in {-1, 0, 1} for v in events):
        raise ValueError("invalid time or feedback")
    reasons = []
    if now - observed >= timedelta(days=ttl):
        reasons.append("TTL")
    if old_version != new_version:
        reasons.append("VERSION")
    if incident:
        reasons.append("INCIDENT")
    if len(events) >= 3 and all(x < 0 for x in events[-3:]):
        reasons.append("SUSTAINED_LOSS")
    path = [S.S9_MONITORING]
    if reasons:
        for target in (S.S10_DECAY_ALERT, S.S11_REVERIFY_OR_REVISE):
            path.append(
                validate_transition(path[-1], target, TransitionEvidence(UUID(int=1)))
            )
    return {
        "reasons": reasons,
        "dry_run_path": [item.value for item in path],
        "pause_recommended": bool(reasons),
        "production_update": False,
    }


def scenarios():
    then = datetime(2025, 1, 1, tzinfo=UTC)
    result = {}
    for name, days, version, events, incident in (
        ("ttl", 30, "v1", [], False),
        ("version", 1, "v2", [], False),
        ("losses", 1, "v1", [-1, -1, -1], False),
        ("swing", 1, "v1", [-1, 1, -1], False),
        ("incident", 1, "v1", [], True),
    ):
        result[name] = monitor(
            then, then + timedelta(days=days), "v1", version, events, incident=incident
        )
    refs = {
        "approval_id": UUID(int=2),
        "l3_confirmation_id": UUID(int=3),
        "reverification_id": UUID(int=4),
    }
    for omitted in refs:
        try:
            reactivation(
                TransitionEvidence(
                    UUID(int=1), **{k: v for k, v in refs.items() if k != omitted}
                )
            )
        except ValueError:
            result["missing_" + omitted] = "BLOCKED"
        else:
            raise ValueError("reactivation bypass")
    result["simulated_complete_review"] = reactivation(
        TransitionEvidence(UUID(int=1), **refs)
    ).value
    result["simulated_rollback"] = rollback(
        [("fixture-v1", 1), ("fixture-v2", 2)], 0, "fixture-reviewer"
    )
    return result


def run(source, review, models, out):
    models.mkdir(parents=True, exist_ok=True)
    out.mkdir(parents=True, exist_ok=True)
    model = model_decision(review)
    write(models / "life-model-decision.csv", model["models"])
    save(models / "life-model-decision.json", model)
    ledger = feedback(
        table(source), datetime.fromtimestamp(source.stat().st_mtime, UTC).isoformat()
    )
    states = aggregate(ledger)
    write(out / "life-feedback.csv", ledger)
    write(out / "life-state.csv", states)
    save(
        out / "life-transition-graph.json",
        {
            "states": {s.value: sorted(t.value for t in TRANSITIONS[s]) for s in S},
            "source": "src/geo/domain/state_machines.py",
            "production_update": False,
        },
    )
    summary = {
        "feedback_rows": len(ledger),
        "families": len({r["family"] for r in ledger}),
        "bodies": len({(r["family"], r["body"]) for r in ledger}),
        "strategy_references": len({r["strategy_ref"] for r in ledger}),
        "mechanisms": len(states),
        "dsl_executions": 0,
        "new_models": 0,
        "production_update": False,
        "scenarios_are_fixtures": True,
        "simulations": scenarios(),
    }
    save(out / "life-summary.json", summary)
    return summary


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("source", "review", "models", "out"):
        p.add_argument(name, type=Path)
    print(run(**vars(p.parse_args())))
