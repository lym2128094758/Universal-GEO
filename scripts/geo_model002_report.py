"""Assemble pilot tables and full article reviews from observed artifacts."""

import argparse
import csv
import json
from collections import Counter
from difflib import SequenceMatcher
from pathlib import Path
from random import Random
from statistics import mean, median

from geo.generation.executor_registry import inventory
from scripts.geo_model002_corpus import DATA, canonical, checked_cases, freeze

TRACE = "09_策略选择与决策轨迹"
LIVE = "08_真实模型请求与响应记录"
RETRIEVAL = "13_E1_E3检索实验"
CASES = "10_完整文章优化结果"
REPRESENTATIVES = {"edu-01", "ce-02", "ind-01", "sw-01", "svc-01", "tour-01"}


def read(path):
    return json.loads(path.read_bytes()) if path.exists() else None


def save(root, name, body):
    dest = root / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    dest.write_text(body.rstrip() + "\n", encoding="utf8")
    return dest


def csv_table(root, name, records, fields=None):
    dest = root / name
    dest.parent.mkdir(parents=True, exist_ok=True)
    with dest.open("w", newline="", encoding="utf-8-sig") as stream:
        writer = csv.DictWriter(
            stream, fieldnames=fields if fields else list(records[0])
        )
        writer.writeheader()
        writer.writerows(records)


def display(value):
    if value is None:
        return "NOT_RUN"
    if isinstance(value, str):
        return value
    return "\n".join(("~~~json", canonical(value).decode().rstrip(), "~~~"))


def representative(out, article, row, retrieval):
    arms = row.get("arms", {})
    e = arms.get("E", {})
    captures = out / LIVE / article["id"]
    actual = [read(p) for p in sorted(captures.glob("provider-*.json"))]
    report = row.get("decision", {})
    source = article["source"]
    doc = [
        ("原始文章全文", source),
        ("系统诊断报告", row.get("diagnosis")),
        ("目标查询", article["query"]),
        ("提取特征", report.get("features")),
        ("策略召回情况", report.get("candidate_strategy_pool")),
        (
            "策略选择理由",
            {k: report.get(k) for k in ("reason", "selected_strategies", "solver")},
        ),
        ("未选策略及原因", report.get("rejection_reasons")),
        ("OptimizationPlan", row.get("plan")),
        ("实发模型提示词", [entry["request"]["messages"] for entry in actual] or None),
        ("模型原始可见返回", [entry["response"]["text"] for entry in actual] or None),
        ("B 组全文", arms.get("B", {}).get("text")),
        ("C 组全文", arms.get("C", {}).get("text")),
        (
            "D 组全文",
            arms.get("D", {}).get("text") or arms.get("D", {}).get("retained"),
        ),
        (
            "E 组各轮全文",
            "\n\n".join(
                f"### Round {stage['round']}\n\n"
                + stage.get("text", stage.get("status", "NOT_RUN"))
                for stage in e.get("rounds", [])
            )
            or e.get("retained"),
        ),
        (
            "逐段修改 Diff",
            {arm: v["unified_diff"] for arm, v in arms.items() if "unified_diff" in v}
            or None,
        ),
        (
            "原文事实与候选事实对照",
            {
                "reference": article["authorized_facts"],
                "literal_presence_by_arm": {
                    arm: {
                        f["id"]: f["statement"] in v["text"]
                        for f in article["authorized_facts"]
                    }
                    for arm, v in arms.items()
                    if "text" in v
                },
            },
        ),
        (
            "WP13 核验结果",
            {
                arm: v.get("wp13") or v.get("verification")
                for arm, v in arms.items()
                if arm != "A"
            },
        ),
        (
            "检索评价结果",
            [
                r
                for r in (retrieval or {}).get("rows", [])
                if r["budget"] == 256 and r["split"] == "structure"
            ]
            or None,
        ),
        (
            "各轮收益变化",
            [
                {k: v.get(k) for k in ("round", "status", "gain")}
                for v in e.get("rounds", [])
            ]
            or None,
        ),
        (
            "最终保留稿及原因",
            f"{e.get('reason', e.get('status', 'NOT_RUN'))}\n\n"
            + (
                e.get("retained") or "暂无动态优化输出。以下保留输入原稿。\n\n" + source
            ),
        ),
    ]
    lines = [
        f"# {article['title']}",
        f"文章族 {article['id']} · {article['partition']}",
    ]
    for number, (title, value) in enumerate(doc, 1):
        lines += [f"## {number:02d} {title}", display(value)]
    return save(out, f"{CASES}/{article['id']}.md", "\n\n".join(lines))


def bootstrap(deltas):
    if len(deltas) < 2:
        return None
    rng = Random(20261224)
    draws = sorted(mean(rng.choices(deltas, k=len(deltas))) for _ in range(2000))
    return [draws[49], draws[1949]]


def summarize_pairs(records, live):
    result = []
    for pair in ("D-A", "D-B", "D-C", "E-D", "E-C"):
        a, b = pair.split("-")
        eligible = {}
        missing = {}
        for case, rows in records.items():
            indexed = {item["arm"]: item for item in rows}
            if case not in live:
                missing[case] = "FIVE_ARM_LIVE_NOT_RUN"
            elif indexed[a]["support"] is None or indexed[b]["support"] is None:
                missing[case] = "RETRIEVAL_OR_CANDIDATE_UNAVAILABLE"
            else:
                eligible[case] = int(indexed[a]["support"]) - int(indexed[b]["support"])
        deltas = list(eligible.values())
        result.append(
            {
                "comparison": pair,
                "planned_families": len(records),
                "effective_families": len(deltas),
                "status": "MEASURED_EXPLORATORY" if deltas else "NOT_RUN",
                "improved": deltas.count(1),
                "regressed": deltas.count(-1),
                "tied": deltas.count(0),
                "effect_risk_difference": mean(deltas) if deltas else None,
                "median_delta": median(deltas) if deltas else None,
                "family_bootstrap_interval_95": bootstrap(deltas),
                "paired_change": eligible,
                "missing": missing,
            }
        )
    return result


def arm_table(case, arms, retrieval):
    for arm in "ABCDE":
        outcome = arms.get(arm, {})
        status = outcome.get("status", "NOT_RUN")
        full = outcome.get("text")
        retained = outcome.get("retained")
        selected = next(
            (
                row
                for row in retrieval
                if row["arm"] == arm
                and row["budget"] == 256
                and row["ranker"] == "rrf"
                and row["split"] == "structure"
                and row["candidate_status"] == status
            ),
            None,
        )
        yield {
            "case_id": case["id"],
            "industry": case["industry"],
            "partition": case["partition"],
            "arm": arm,
            "status": status,
            "source_chars": len(case["source"]),
            "candidate_chars": len(full) if full else None,
            "retained_chars": len(retained) if retained else None,
            "support": False
            if status in {"FAILED", "BLOCKED"}
            else (selected["full_exact_evidence_support"] if selected else None),
            "fact_retention_exact": mean(
                fact["statement"] in full for fact in case["authorized_facts"]
            )
            if full
            else None,
            "changed": full != case["source"]
            if full is not None
            else False
            if status == "NO_OP"
            else None,
            "candidate_line_edit_ratio": 1
            - SequenceMatcher(
                None, case["source"].splitlines(), full.splitlines(), autojunk=False
            ).ratio()
            if full is not None
            else None,
            "unauthorized_fact_rate": None,
            "false_block_rate": None,
            "failure_cause": outcome.get("reason")
            or outcome.get("receipt", {}).get("failure_reason"),
        }


def cost_rows(case, row):
    arms = row.get("arms", {})
    for charge in row.get("ledger", []):
        counts = charge.get("usage_json") or {}
        yield {
            "case_id": case,
            "arm": next(
                (
                    arm
                    for arm, data in arms.items()
                    if data.get("trace_id") == charge["trace_id"]
                ),
                None,
            ),
            "call_id": charge["call_id"],
            "trace_id": charge["trace_id"],
            "requested_model": charge["requested_model"],
            "returned_model": charge["returned_model"],
            "prompt_tokens": counts.get("prompt_tokens"),
            "completion_tokens": counts.get("completion_tokens"),
            "reasoning_tokens": counts.get("reasoning_tokens"),
            "cached_tokens": counts.get("cached_tokens"),
            "ink_points_estimated": charge["charged_ink_points"],
            "status": charge["status"],
            "outcome": charge["outcome"],
            "duration_ms": charge["ledger_duration_ms"],
        }


def write_operation_matrix(out):
    operations = read(DATA.parent / "operations" / "operations_v1.json")
    csv_table(
        out,
        "04_62项原子操作实施矩阵/operations.csv",
        [
            {
                "operation_id": operation["operation_id"],
                "strategy_id": operation["parent_strategy_id"],
                "scope": operation["target_scope"],
                "catalogue_state": operation["implementation_status"],
                "executor": spec.executor_id,
                "executor_type": spec.executor_type,
                "input_requirements": " | ".join(operation["required_inputs"]),
                "output_contract": operation["expected_output"],
                "live_status": "NOT_RUN",
                "note": "近似隔离操作 ISO_SEMANTIC_0001 另计。"
                if spec.operation_id == "OP_01A"
                else "",
                "risk": operation["risk_level"],
            }
            for operation, spec in zip(operations, inventory(operations), strict=True)
        ],
    )


def assemble(out):
    strategies = {f"STR_CORE_{i:04}": Counter() for i in range(1, 19)}
    records, usage, links, live, real_ops = {}, [], [], set(), set()
    for case in checked_cases():
        key = case["id"]
        actual = read(out / LIVE / key / "result.json")
        if actual is not None:
            live.add(key)
        row = actual or read(out / TRACE / key / "result.json") or {}
        ranking = read(out / RETRIEVAL / f"{key}.json")
        report, plan, arms = (
            row.get(field, {}) for field in ("decision", "plan", "arms")
        )
        records[key] = list(arm_table(case, arms, (ranking or {}).get("rows", [])))
        usage.extend(cost_rows(key, row))
        if key in REPRESENTATIVES:
            path = representative(out, case, row, ranking).relative_to(out).as_posix()
            links.append(f"- [{case['title']}](<{path}>)")
        for candidate in report.get("candidate_strategy_pool", []):
            metrics = strategies[candidate["strategy_id"]]
            metrics["recalled"] += 1
            metrics["eligible"] += bool(candidate.get("planning_eligible"))
            metrics["selected"] += candidate["strategy_id"] in report.get(
                "selected_strategies", []
            )
        if report.get("special_action_strategy") == "STR_CORE_0018":
            strategies["STR_CORE_0018"].update(("selected", "plan_count", "retained"))
        d = arms.get("D", {})
        for slot in plan.get("slots", []):
            metrics = strategies[slot["strategy_id"]]
            metrics["plan_count"] += 1
            metrics["slot_count"] += len(slot["target_block_ids"])
            if actual and d["status"] != "NOT_RUN":
                metrics["attempted"] += 1
                received = bool(d.get("receipt", {}).get("calls"))
                metrics["real_model_execution"] += received
                metrics["success"] += bool(d.get("text"))
                for key_metric, status in [
                    ("verified_pass", "PASS"),
                    ("manual_review", "REVIEW_REQUIRED"),
                    ("blocked", "BLOCKED"),
                    ("retained", "PASS"),
                ]:
                    metrics[key_metric] += d["status"] == status
                if received and d["status"] == "PASS":
                    real_ops.add(slot["operation_id"])
                charges = [
                    float(a["charged_ink_points"])
                    for a in row.get("ledger", [])
                    if d.get("trace_id") == a["trace_id"]
                    and a["charged_ink_points"] is not None
                ]
                if charges:
                    metrics["cost_sum"] += sum(charges)
                    metrics["cost_count"] += 1
    fields = (
        "recalled",
        "eligible",
        "selected",
        "plan_count",
        "slot_count",
        "attempted",
        "real_model_execution",
        "success",
        "verified_pass",
        "manual_review",
        "blocked",
        "retained",
    )
    csv_table(
        out,
        "strategy_metrics.csv",
        [
            {
                "strategy_id": s,
                **{field: counts[field] for field in fields},
                "avg_estimated_ink_points": counts["cost_sum"] / counts["cost_count"]
                if counts["cost_count"]
                else None,
                "observed_gain": None,
            }
            for s, counts in strategies.items()
        ],
    )
    write_operation_matrix(out)
    csv_table(
        out,
        "model_usage.csv",
        usage,
        (
            "case_id",
            "arm",
            "call_id",
            "trace_id",
            "requested_model",
            "returned_model",
            "prompt_tokens",
            "completion_tokens",
            "reasoning_tokens",
            "cached_tokens",
            "ink_points_estimated",
            "status",
            "outcome",
            "duration_ms",
        ),
    )
    csv_table(
        out,
        "experiment_results.csv",
        [item for rows in records.values() for item in rows],
    )
    save(
        out,
        "17_统计分析与可复现实验/paired.json",
        canonical(summarize_pairs(records, live)).decode(),
    )
    summary = {
        "status": "PARTIALLY_IMPLEMENTED",
        "pilot_preregistration": freeze()["protocol"],
        "planned_families": len(records),
        "planned_cells": len(records) * 5,
        "database_planned_families": sum(
            (out / TRACE / case / "result.json").exists() for case in records
        ),
        "local_e3_families": sum(
            (out / RETRIEVAL / f"{case}.json").exists() for case in records
        ),
        "live_cases_with_result": len(live),
        "provider_ledger_attempts": len(usage),
        "live_status": "MEASURED_PARTIAL" if usage else "NOT_RUN",
        "model_tokens": {
            key: sum(int(x[key]) for x in usage if x[key] is not None)
            for key in ("prompt_tokens", "completion_tokens", "reasoning_tokens")
        },
        "estimated_ink_points": sum(
            float(x["ink_points_estimated"])
            for x in usage
            if x["ink_points_estimated"] is not None
        ),
        "actual_ink_points": None if usage else 0,
        "real_validated_frozen_operations": 0,
        "real_validated_isolated_operation_ids": sorted(real_ops),
        "no_op": sum(r[3]["status"] == "NO_OP" for r in records.values()),
        "local_d_slots": sum(c["slot_count"] for c in strategies.values()),
        "arm_status": {
            arm: dict(Counter(r[i]["status"] for r in records.values()))
            for i, arm in enumerate("ABCDE")
        },
        "independent_nli": "NOT_RUN",
        "equal_compute_comparison": "NOT_RUN",
        "publication": "NOT_RUN",
    }
    save(out, "acceptance.json", canonical(summary).decode())
    save(out, "article_comparison.md", "# 六行业完整文章对照\n\n" + "\n".join(links))
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    print(json.dumps(assemble(parser.parse_args().output), ensure_ascii=False))


if __name__ == "__main__":
    main()
