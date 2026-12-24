"""Generate the Pilot-002 report from observed artifacts and the frozen Pilot-001."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import datetime
from difflib import SequenceMatcher
from hashlib import sha256
from pathlib import Path
from shutil import copy2
from statistics import mean
from uuid import NAMESPACE_DNS, uuid5

from geo.experiments.exp_statistics import paired
from geo.experiments.r1_gain import Observation, gains, planning_cues
from geo.generation.executor_registry import inventory
from geo.generation.open_slots import BY_OPERATION
from geo.verification.evidence_alignment import classify
from scripts.geo_model002_r1_corpus import DATA, checked_cases, manifest
from scripts.geo_model002_r1_run import PREPARED, RESULTS, save, saved

PAIRS = ("D-A", "D-B", "D-C", "E-D", "E-C")
STRATEGIES = tuple(f"STR_CORE_{i:04d}" for i in range(1, 19))


def markdown(file, text):
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(text.rstrip() + "\n", encoding="utf8")


def table(file, lines):
    file.parent.mkdir(parents=True, exist_ok=True)
    with file.open("w", encoding="utf-8-sig", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(lines[0]))
        writer.writeheader()
        writer.writerows(lines)


def audit_pilot001(historical, delivery):
    traces = historical / "09_策略选择与决策轨迹"
    retrieval = historical / "13_E1_E3检索实验"
    reviewed = []
    for path in sorted(traces.glob("*/result.json")):
        record = saved(path)
        case = record["case_id"]
        index = saved(retrieval / f"{case}.json")
        baseline = next(
            item
            for item in index["rows"]
            if item["arm"] == "A"
            and item["budget"] == 256
            and item["split"] == "structure"
            and item["ranker"] == "rrf"
        )
        reviewed.append(
            {
                "case": case,
                "selected": record["decision"]["selected_strategies"],
                "no_op": record["arms"]["D"]["status"] == "NO_OP",
                "a_complete": baseline["full_exact_evidence_support"],
                "opening_for_improvement": not baseline["full_exact_evidence_support"]
                and bool(record["plan"]["slots"]),
                "excluded": record["decision"]["rejection_reasons"],
            }
        )
    result = {
        "families": len(reviewed),
        "strategy_selection": dict(Counter(s for r in reviewed for s in r["selected"])),
        "no_op": sum(r["no_op"] for r in reviewed),
        "a_complete": sum(r["a_complete"] for r in reviewed),
        "no_op_with_incomplete_a": sum(
            r["no_op"] and not r["a_complete"] for r in reviewed
        ),
        "eligible_primary_gain": sum(r["opening_for_improvement"] for r in reviewed),
        "rows": reviewed,
    }
    save(delivery / "01_总设计师问题逐项复核" / "pilot001-audit.json", result)
    preserved = delivery / "07_Pilot001原始冻结实验"
    checks = {}
    for folder, pattern in (
        ("06_六行业实验原文与授权事实", "**/*"),
        ("09_策略选择与决策轨迹", "*/result.json"),
        ("13_E1_E3检索实验", "*.json"),
    ):
        for path in sorted((historical / folder).glob(pattern)):
            if path.is_file():
                relative = path.relative_to(historical)
                target = preserved / relative
                target.parent.mkdir(parents=True, exist_ok=True)
                if target.exists() and target.read_bytes() != path.read_bytes():
                    raise ValueError("Preserved Pilot-001 copy differs.")
                if not target.exists():
                    copy2(path, target)
                checks[relative.as_posix()] = sha256(path.read_bytes()).hexdigest()
    for name in ("experiment_results.csv", "acceptance.json"):
        target = preserved / name
        data = (historical / name).read_bytes()
        if target.exists() and target.read_bytes() != data:
            raise ValueError("Preserved Pilot-001 summary differs.")
        if not target.exists():
            target.write_bytes(data)
        checks[name] = sha256(data).hexdigest()
    save(preserved / "source-hashes.json", checks)
    return result


FUNNEL = (
    "strategy",
    "article_families",
    "query_inputs",
    "necessary_features_available",
    "required_true",
    "excluded_true",
    "unknown",
    "fact_gate_ready",
    "prerequisites_satisfied",
    "executor_available",
    "solver_candidate",
    "selected",
    "slots",
    "live_modified",
    "wp13_passed",
    "retained",
)


def output_case(delivery, case, experiments):
    sections = [
        f"# {case['title']}",
        f"文章族 · {case['partition']}",
        "## 原文全文",
        case["source"],
        "## 预注册查询",
        "\n".join(q["query"] for q in case["questions"]),
    ]
    for query, result, preflight in experiments:
        arms = result.get("arms", {})
        decision = preflight.get("offer", {}).get("report", {})
        sections += [
            f"## {query['id']} · {query['query']}",
            "### 决策与编辑槽",
            "~~~json\n"
            + json.dumps(
                {
                    "selected": decision.get("selected_strategies"),
                    "rejected": decision.get("rejection_reasons"),
                    "plan": preflight.get("offer", {}).get("plan"),
                },
                ensure_ascii=False,
                indent=2,
            )
            + "\n~~~",
        ]
        for arm in "ABCDE":
            outcome = arms.get(arm, {})
            sections.extend(
                (
                    f"### {arm} 组",
                    outcome.get("status", "NOT_RUN" if arm != "A" else "SOURCE_FROZEN"),
                )
            )
            if outcome.get("raw"):
                sections += ["#### 原始生成稿", outcome["raw"]]
            if outcome.get("retained"):
                sections += ["#### 最终交付稿", outcome["retained"]]
            for stage in outcome.get("rounds", []):
                if content := stage.get("outcome", {}).get("text"):
                    sections += [f"#### 第 {stage['round']} 轮全过程候选", content]
    markdown(
        delivery / "09_六行业文章完整对照" / f"{case['id']}.md", "\n\n".join(sections)
    )


def evaluation(case, query, arm, result, ranking, ledger):
    """Keep the raw and retained artifacts independent, even after rollback."""
    source = case["source"]
    observed = {}
    for row in ranking:
        if (
            row["query_id"] == query["id"]
            and row["budget"] == 256
            and row["ranker"] == "rrf"
            and row["split"] == "structure"
        ):
            observed[row["arm"], row["artifact"]] = row
    traces = {
        result.get("trace_id"),
        result.get("execution", {}).get("receipt", {}).get("trace_id"),
    }
    traces.update(
        stage.get("outcome", {}).get("receipt", {}).get("trace_id")
        for stage in result.get("rounds", [])
    )
    attempts = [row for row in ledger if row["trace_id"] in traces]
    known_cost = (
        sum(float(row["charged_ink_points"]) for row in attempts)
        if all(row["charged_ink_points"] is not None for row in attempts)
        else None
    )
    calls = [row["usage_json"] for row in attempts if row.get("usage_json")]
    metrics = {
        "calls": len(attempts),
        "ink_points": known_cost if arm == "A" or result else None,
        "prompt_tokens": sum(c.get("prompt_tokens", 0) for c in calls)
        if calls
        else None,
        "completion_tokens": sum(c.get("completion_tokens", 0) for c in calls)
        if calls
        else None,
        "reasoning_tokens": sum(c["reasoning_tokens"] for c in calls)
        if calls and all("reasoning_tokens" in c for c in calls)
        else None,
        "elapsed_ms": sum(
            (
                datetime.fromisoformat(row["settled_at"])
                - datetime.fromisoformat(row["created_at"])
            ).total_seconds()
            * 1000
            for row in attempts
            if row.get("settled_at")
        )
        if attempts
        else None,
    }
    required = case["fact_inventory"]
    evidence = [f["claim"] for f in case["facts"]]
    baseline = observed.get(("A", "delivered"))

    def measurement(body, row, status, count):
        cues = planning_cues(source, body, query["query"], evidence)
        if row:
            cues.update(
                budget_evidence=row["necessary_fact_coverage"], rank_quality=row["mrr"]
            )
        changes = sum(
            max(b - a, d - c)
            for tag, a, b, c, d in SequenceMatcher(
                None, source, body, autojunk=True
            ).get_opcodes()
            if tag != "equal"
        )
        return Observation(
            status,
            sha256(body.encode()).hexdigest(),
            cues,
            changes / len(source),
            known_cost,
            count,
        )

    root = measurement(source, baseline, "PASS", 0)
    for stage in ("raw", "delivered"):
        body = result.get("raw" if stage == "raw" else "retained")
        if arm == "A" and stage == "delivered":
            body = source
        row = observed.get((arm, stage))
        prefix = stage + "_"
        labels = [classify(fact, body) for fact in required] if body else []
        metrics.update(
            {
                prefix + "support": row["full_rule_supported"] if row else None,
                prefix + "exact_support": row["full_lexical_match"] if row else None,
                prefix + "fact_labels": "|".join(labels),
                prefix + "fact_coverage": sum(
                    v in {"RULE_EQUIVALENT", "EXACT"} for v in labels
                )
                / len(labels)
                if labels
                else None,
                prefix + "condition_retention": None,
                prefix + "edit_ratio": None,
                prefix + "independent_net": None,
                prefix + "length_delta": len(body) - len(source) if body else None,
            }
        )
        if body:
            status = result.get("status", "PASS")
            if stage == "delivered" and body == source:
                status = "PASS"
            if arm == "E" and stage == "raw":
                status = next(
                    (
                        row["outcome"]
                        .get("verification", {})
                        .get("deterministic_status")
                        for row in reversed(result["rounds"])
                        if row.get("outcome", {}).get("text")
                    ),
                    "REVIEW_REQUIRED",
                )
            count = (
                sum("outcome" in row for row in result.get("rounds", []))
                if arm == "E"
                else int(bool(attempts))
            )
            candidate = measurement(body, row, status, count)
            metrics[prefix + "edit_ratio"] = candidate.edit_ratio
            metrics[prefix + "condition_retention"] = candidate.metrics[
                "condition_retention"
            ]
            metrics[prefix + "independent_net"] = gains(root, candidate)["net"]
    return metrics


def planning_study(delivery):
    study = delivery / "06_动态规划修订" / "synthetic-search.jsonl"
    if not study.exists():
        return
    rows = defaultdict(list)
    for line in study.read_text(encoding="utf8").splitlines():
        entry = json.loads(line)
        rows[entry["method"]].append(entry)
    table(
        study.parent / "algorithm-comparison.csv",
        [
            {
                "method": key,
                "cases": len(items),
                "mean_gain": mean(item["gain"] for item in items),
                "mean_s": mean(item["wall_s"] for item in items),
                "mean_actions": mean(len(item["actions"]) for item in items),
                "scope": "SYNTHETIC_SHADOW_ONLY",
            }
            for key, items in sorted(rows.items())
        ],
    )


def assemble(delivery, historical=None):
    cases = checked_cases()
    planning_study(delivery)
    paid = saved(delivery / RESULTS / "ledger.json") or []
    original = (
        audit_pilot001(historical, delivery)
        if historical and historical.exists()
        else None
    )
    counters = defaultdict(Counter)
    family_seen = defaultdict(set)
    raw_records, rankings = [], {}
    statuses, generations, plans = Counter(), Counter(), Counter()
    exclusions = defaultdict(Counter)
    primary = {}
    no_op, complete_queries, actual_cells = 0, 0, set()
    for case in cases:
        acquisition = []
        retrieval = saved(delivery / "12_检索与证据覆盖" / f"{case['id']}.json")
        if retrieval:
            rankings[case["id"]] = len(retrieval["rows"])
        for query in case["questions"]:
            prefix = Path(case["id"]) / query["id"] / "result.json"
            experiment = saved(delivery / RESULTS / prefix) or {}
            preflight = experiment or saved(delivery / PREPARED / prefix) or {}
            report = preflight.get("offer", {}).get("report", {})
            plan = preflight.get("offer", {}).get("plan", {})
            if report:
                complete_queries += 1
            if plan.get("disposition") == "PRESERVE_ORIGINAL":
                no_op += 1
            for key in report.get("selected_strategies", ()):
                plans[key] += 1
            required_for = defaultdict(set)
            for antecedent, dependent in report.get("constraint_snapshot", {}).get(
                "requires", []
            ):
                required_for[dependent].add(antecedent)
            options = {
                row["strategy_id"]: row for row in report.get("solver_inputs", [])
            }
            allowed = {key for key, item in options.items() if item["eligible"]}
            for node in report.get("candidate_strategy_pool", []):
                key = node["strategy_id"]
                family_seen[key].add(case["family"])
                exclusions[key].update(report.get("rejection_reasons", {}).get(key, []))
                counter = counters[key]
                counter.update(
                    {
                        "query_inputs": 1,
                        "necessary_features_available": all(
                            test["truth"] != "UNKNOWN" for test in node["conditions"]
                        ),
                        "required_true": node["required"] == "TRUE",
                        "excluded_true": node["excluded"] == "TRUE",
                        "unknown": "UNKNOWN" in (node["required"], node["excluded"]),
                        "fact_gate_ready": not node["missing_fact_types"],
                        "prerequisites_satisfied": required_for[key] <= allowed,
                        "executor_available": node.get(
                            "research_executor_available", key == "STR_CORE_0018"
                        ),
                        "solver_candidate": key in allowed,
                        "selected": key in report["selected_strategies"]
                        or key == report.get("special_action_strategy"),
                        "slots": sum(
                            s["strategy_id"] == key for s in plan.get("slots", [])
                        ),
                    }
                )
            arms = experiment.get("arms", {})
            if arms:
                actual_cells.add((case["id"], query["id"]))
            for arm in "ABCDE":
                outcome = arms.get(arm, {})
                default = "PASS" if arm == "A" else "NOT_RUN"
                status = outcome.get("status", default)
                statuses[f"{arm}:{status}"] += 1
                retrieved = next(
                    (
                        item
                        for item in (retrieval or {}).get("rows", [])
                        if item["arm"] == arm
                        and item["query_id"] == query["id"]
                        and item["artifact"] == "delivered"
                        and item["budget"] == 256
                        and item["split"] == "structure"
                        and item["ranker"] == "rrf"
                    ),
                    None,
                )
                if retrieved:
                    primary[(case["id"], query["id"], arm)] = retrieved[
                        "full_rule_supported"
                    ]
                raw = outcome.get("raw")
                if arm == "E" and raw:
                    observed = next(
                        (
                            stage["outcome"]
                            for stage in reversed(outcome["rounds"])
                            if stage.get("outcome", {}).get("text")
                        ),
                        {},
                    )
                    raw_audit = observed.get("verification", {}).get(
                        "deterministic_status"
                    )
                else:
                    raw_audit = outcome.get("audit", {}).get("status")
                if arm == "D" and outcome.get("execution"):
                    raw_audit = (
                        outcome["execution"]
                        .get("verification", {})
                        .get("deterministic_status", raw_audit)
                    )
                raw_records.append(
                    {
                        **evaluation(
                            case,
                            query,
                            arm,
                            outcome,
                            (retrieval or {}).get("rows", []),
                            paid,
                        ),
                        "article_family": case["id"],
                        "partition": case["partition"],
                        "query": query["id"],
                        "arm": arm,
                        "status": status,
                        "source_chars": len(case["source"]),
                        "raw_chars": len(raw) if raw is not None else None,
                        "delivered_chars": len(outcome["retained"])
                        if "retained" in outcome
                        else None,
                        "raw_fact_audit": raw_audit,
                        "evidence_grade": retrieved["grade"] if retrieved else None,
                        "complete_support": retrieved["full_rule_supported"]
                        if retrieved
                        else None,
                        "retrieval_coverage": retrieved["necessary_fact_coverage"]
                        if retrieved
                        else None,
                        "unique_evidence_recall": retrieved[
                            "unique_evidence_recall_at_5"
                        ]
                        if retrieved
                        else None,
                        "mrr": retrieved["mrr"] if retrieved else None,
                        "ndcg": retrieved["ndcg_at_5"] if retrieved else None,
                    }
                )
                if arm == "D" and (run := outcome.get("execution")):
                    for patch in run.get("receipt", {}).get("patches", []):
                        strategy = patch["strategy_id"]
                        generations[strategy] += 1
                        counters[strategy]["live_modified"] += 1
                        counters[strategy]["wp13_passed"] += (
                            run.get("can_continue") is True
                        )
                        counters[strategy]["retained"] += outcome.get(
                            "raw"
                        ) == outcome.get("retained")
            acquisition.append((query, experiment, preflight))
            if arms:
                for arm, item in arms.items():
                    if item.get("audit") or item.get("execution"):
                        save(
                            delivery
                            / "11_WP13独立核验"
                            / case["id"]
                            / query["id"]
                            / f"{arm}.json",
                            {
                                "independent": item.get("audit"),
                                "wp13": item.get("execution", {}).get("verification"),
                            },
                        )
                    if item.get("status") in ("FAILED", "BLOCKED", "REVIEW_REQUIRED"):
                        save(
                            delivery
                            / "15_失败案例"
                            / case["id"]
                            / query["id"]
                            / f"{arm}.json",
                            {
                                "status": item["status"],
                                "reason": item.get("reason"),
                                "raw": item.get("raw"),
                            },
                        )
                save(
                    delivery
                    / "13_多轮逐步收益变化"
                    / case["id"]
                    / f"{query['id']}.json",
                    arms["E"],
                )
        if case["id"].endswith(("-05", "-03")):
            output_case(delivery, case, acquisition)
    save(
        delivery / "02_18条策略触发漏斗" / "exclusion-counts.json",
        {key: dict(exclusions[key]) for key in STRATEGIES},
    )
    table(
        delivery / "02_18条策略触发漏斗" / "funnel.csv",
        [
            {
                "strategy": key,
                "article_families": len(family_seen[key]),
                **{field: counters[key][field] for field in FUNNEL[2:]},
            }
            for key in STRATEGIES
        ],
    )
    table(delivery / "08_Pilot002新增实验" / "experiment_results.csv", raw_records)
    ops = json.loads((DATA.parent / "operations" / "operations_v1.json").read_bytes())
    specs = inventory(ops)
    table(
        delivery / "03_62项操作能力矩阵" / "operations.csv",
        [
            {
                "id": row["operation_id"],
                "strategy": row["parent_strategy_id"],
                "scope": row["target_scope"],
                "legacy_executor": spec.executor_type,
                "r1_open_slot": spec.operation_id in BY_OPERATION,
                "input": " | ".join(row["required_inputs"]),
                "contract": row["expected_output"],
                "risk": row["risk_level"],
                "live_evidence": (
                    generations[BY_OPERATION[spec.operation_id]]
                    if spec.operation_id in BY_OPERATION
                    else 0
                ),
            }
            for row, spec in zip(ops, specs, strict=True)
        ],
    )
    differences = {}
    for pair in PAIRS:
        left, right = pair.split("-")
        observed = {}
        missing = []
        for case in cases:
            if case["partition"] != "natural_holdout":
                continue
            keys = [(case["id"], query["id"]) for query in case["questions"]]
            if not all(
                key in actual_cells
                and (*key, left) in primary
                and (*key, right) in primary
                for key in keys
            ):
                missing.append(case["id"])
                continue
            observed[uuid5(NAMESPACE_DNS, case["id"])] = (
                mean(primary[(*key, left)] for key in keys),
                mean(primary[(*key, right)] for key in keys),
            )
        differences[pair] = paired(observed, seed=20261224) | {
            "missing_families": missing
        }
    save(delivery / "14_统计分析" / "paired.json", differences)
    groups = []
    for partition in ("development", "challenge", "natural_holdout"):
        for arm in "ABCDE":
            group = [
                r
                for r in raw_records
                if r["partition"] == partition and r["arm"] == arm
            ]
            complete = [r for r in group if r["delivered_support"] is not None]
            tested = [r for r in group if r["status"] != "NOT_RUN"]
            groups.append(
                {
                    "partition": partition,
                    "arm": arm,
                    "planned_queries": len(group),
                    "observed_queries": len(complete),
                    "family_count": len({r["article_family"] for r in complete}),
                    "support": mean(r["delivered_support"] for r in complete)
                    if complete
                    else None,
                    "raw_support": mean(
                        r["raw_support"] for r in group if r["raw_support"] is not None
                    )
                    if any(r["raw_support"] is not None for r in group)
                    else None,
                    "blocked_rate": mean(r["status"] == "BLOCKED" for r in tested)
                    if tested
                    else None,
                    "review_rate": mean(
                        r["status"] == "REVIEW_REQUIRED" for r in tested
                    )
                    if tested
                    else None,
                    "failed": sum(r["status"] == "FAILED" for r in tested),
                }
            )
    table(delivery / "14_统计分析" / "arm_summary.csv", groups)
    usage = Counter()
    for row in paid:
        for key, value in (row["usage_json"] or {}).items():
            if isinstance(value, int):
                usage[key] += value
    charges = [
        float(row["charged_ink_points"])
        for row in paid
        if row["charged_ink_points"] is not None
    ]
    save(
        delivery / "16_模型费用" / "usage.json",
        {
            "calls": len(paid),
            "usage": dict(usage),
            "estimated_known_ink_points": sum(charges),
            "unresolved": sum(row["status"] in {"pending", "reserved"} for row in paid),
            "rows": paid,
        },
    )
    summary = {
        "status": "PARTIALLY_IMPLEMENTED",
        "protocol": manifest()["protocol"],
        "new_families": len(cases),
        "query_inputs": sum(len(case["questions"]) for case in cases),
        "postgres_approved_input_queries": complete_queries,
        "planned_strategies": dict(plans),
        "no_op": no_op,
        "e3_families": len(rankings),
        "e3_rows": sum(rankings.values()),
        "live_queries_with_results": len(actual_cells),
        "external_attempts": len(paid),
        "estimated_known_ink_points": sum(charges),
        "usage": dict(usage),
        "statuses": dict(statuses),
        "independent_nli": "NOT_RUN",
        "pilot001": {k: v for k, v in original.items() if k != "rows"}
        if original
        else None,
        "paid_state": "OBSERVED_PARTIAL" if paid else "NOT_RUN",
    }
    previous = saved(delivery / "acceptance.json") or {}
    summary.update(
        {
            key: previous[key]
            for key in ("regression", "commit", "migration")
            if key in previous
        }
    )
    save(delivery / "acceptance.json", summary)
    from scripts.geo_model002_r1_delivery import write_report

    write_report(delivery, summary, groups, raw_records)
    return summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("delivery", type=Path)
    parser.add_argument(
        "--pilot001", type=Path, default=Path("D:/gpt/outputs/GEO-MODEL-002")
    )
    args = parser.parse_args()
    print(json.dumps(assemble(args.delivery, args.pilot001), ensure_ascii=False))


if __name__ == "__main__":
    main()
