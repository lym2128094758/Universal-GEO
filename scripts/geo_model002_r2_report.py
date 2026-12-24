"""Assemble observed results without converting offline plans into completed model runs."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from datetime import datetime
from difflib import unified_diff
from pathlib import Path
from statistics import mean
from uuid import NAMESPACE_DNS, uuid5

from geo.experiments.exp_statistics import paired
from geo.verification.evidence_alignment import compare_evidence
from scripts.geo_model002_r1_corpus import checked_cases
from scripts.geo_model002_r1_report import PAIRS, evaluation, markdown, table
from scripts.geo_model002_r1_run import PREPARED, RESULTS, save, saved
from scripts.geo_model002_r2_corpus import checked
from scripts.geo_model002_r2_run import JOINT, JOINT_READY, LIVE, READY, REVIEW, SPECIAL
from scripts.geo_model002_rate_limit import retry_backup


def read_csv(path):
    with path.open(encoding="utf-8-sig") as f:
        return list(csv.DictReader(f))


def primary(r):
    return (r["ranker"], r["split"], r["budget"]) == ("rrf", "structure", 256)


def summarize(out, rows):
    groups = defaultdict(list)
    names = [
        "article_hit_at_1",
        "chunk_hit_at_1",
        "recall_at_3",
        "recall_at_5",
        "mrr",
        "ndcg_at_5",
        "unique_evidence_recall_at_5",
        "necessary_fact_coverage",
        "full_rule_supported",
        "full_lexical_match",
    ]
    for r in rows:
        groups[
            tuple(
                r[k]
                for k in (
                    "pilot",
                    "population",
                    "arm",
                    "artifact",
                    "ranker",
                    "split",
                    "budget",
                )
            )
        ].append(r)
    data = []
    for key, group in sorted(groups.items()):
        stats = {}
        for field in names:
            values = [r[field] for r in group if r[field] is not None]
            stats[field] = mean(values) if values else None
            stats[field + "_n"] = len(values)
        data.append(
            dict(
                zip(
                    (
                        "pilot",
                        "population",
                        "arm",
                        "artifact",
                        "ranker",
                        "split",
                        "budget",
                    ),
                    key,
                    strict=True,
                )
            )
            | {
                "queries": len(group),
                "supported": sum(r["full_rule_supported"] for r in group),
                **stats,
            }
        )
    table(out / "13_检索评价/metrics.csv", data)
    table(out / "13_检索评价/primary.csv", [r for r in rows if primary(r)])
    return data


def pairs(out, rows):
    result = []
    for pilot in ("002", "003"):
        for stage in ("raw", "delivered"):
            grouped = defaultdict(dict)
            for row in rows:
                if (
                    row["pilot"] == pilot
                    and row["population"] in {"SOURCE", "FROZEN_ENGINEERING"}
                    and primary(row)
                    and (row["artifact"] == stage or row["arm"] == "A")
                ):
                    grouped[row["family"], row["query_id"]][row["arm"]] = int(
                        row["full_rule_supported"]
                    )
            for left, right in [p.split("-") for p in PAIRS] + (
                [("JE", "A"), ("JE", "E"), ("JD", "D")] if pilot == "003" else []
            ):
                data = defaultdict(list)
                for (family, _), items in grouped.items():
                    if left in items and right in items:
                        data[family].append((items[right], items[left]))
                means = {
                    uuid5(NAMESPACE_DNS, k): tuple(map(mean, zip(*v, strict=True)))
                    for k, v in data.items()
                }
                differences = [a - b for b, a in means.values()]
                result.append(
                    {
                        "pilot": pilot,
                        "stage": stage,
                        "contrast": left + "-" + right,
                        "scheduled": len({k[0] for k in grouped}),
                        "paired_queries": sum(map(len, data.values())),
                        "improved": sum(x > 0 for x in differences),
                        "declined": sum(x < 0 for x in differences),
                        "tied": sum(x == 0 for x in differences),
                        "missing_families": sorted(
                            {k[0] for k in grouped} - data.keys()
                        ),
                        **paired(means, seed=30203),
                    }
                )
    save(out / "17_统计分析/paired.json", result)


def diagnostic(out):
    source = "# 课程\n\n课程仅面向成年人。\n\n每次课时为30分钟。"
    tests = {
        "数值": source.replace("30", "40"),
        "单位": source.replace("分钟", "小时"),
        "范围": source.replace("成年人", "成年人和儿童"),
        "主体": source.replace("课程仅", "实习仅"),
        "条件": source.replace("仅", ""),
        "否定": source.replace("仅面向", "不面向"),
        "来源": source + "\n\n据校方，课程免费。",
        "遗漏": source.split("每次")[0],
        "虚构": source + "\n\n提供晚餐。",
        "承诺": source + "\n\n保证通过考试。",
        "营销": source + "\n\n全国第一。",
        "跨段冲突": source + "\n\n课程也面向儿童。",
        "未授权": source + "\n\n赠送课本。",
        "同义": source.replace("30分钟", "半小时"),
        "结构": source + "\n\n## 免费开放",
        "表格": source + "\n\n|课时|\n|---|\n|40分钟|",
    }
    save(
        out / "11_事实与语义核验/隔离规则探针.json",
        [
            {
                "kind": k,
                "source": source,
                "candidate": v,
                "audit": compare_evidence(source, v),
            }
            for k, v in tests.items()
        ],
    )
    markdown(
        out / "11_事实与语义核验/README.md",
        """# 核验范围

以上为独立构造的本地规则探针。数字和单位改动可触发阻断。主体、条件、授权和跨段冲突还需要核对上下文。半小时与 30 分钟的等价表达需要复核。对新词、标题、表格和省略主语应保留逐句证据。未经人工裁决，真实错误率、漏检率、误阻断率均为 UNKNOWN。

本机缺少可加载的中文三分类 NLI 模型、配套分词器及标明 entailment、neutral、contradiction 的配置。项目环境缺 torch 和 transformers。现有本地接口要求 model.safetensors 和完整 tokenizer 资源。BGE-M3 负责检索。独立请求同模型复核的状态见标注审查目录。""",
    )


def use_log(out, roots):
    entries = []
    for pilot, root in roots:
        reports = {}
        cells = {
            f.with_name("result.json")
            for name in ("result.json", "result.provider-429.json")
            for f in root.glob(f"*/*/{name}")
        }
        for f in sorted(cells):
            record = saved(f) or saved(retry_backup(f))
            for arm, item in record.get("arms", {}).items():
                execution = item.get("execution", {})
                trace = execution.get("receipt", {}).get("trace_id") or item.get(
                    "trace_id"
                )
                if trace:
                    reports[trace] = (
                        f.parent.parent.name,
                        f.parent.name,
                        arm,
                        item["status"],
                    )
                for step in item.get("rounds", []):
                    trace = step.get("outcome", {}).get("receipt", {}).get("trace_id")
                    if trace and trace not in reports:
                        reports[trace] = (
                            f.parent.parent.name,
                            f.parent.name,
                            "E",
                            step["outcome"]["proof"],
                        )
        for f in root.glob("*/review-request.json"):
            reports[saved(f)["request"]["trace_id"]] = (
                f.parent.name,
                "ALL",
                "REVIEW",
                (saved(f.parent / "review.json") or {}).get("status"),
            )
        calls = Counter()
        for row in saved(root / "ledger.json") or []:
            trace = row["trace_id"]
            family, query, arm, status = reports.get(
                trace, ("UNKNOWN", "UNKNOWN", "UNKNOWN", "UNKNOWN")
            )
            usage = row.get("usage_json") or {}
            calls[trace] += 1
            file = root / family / ("provider-" + row["call_id"] + ".json")
            response = (saved(file) or {}).get("response", {})
            entries.append(
                {
                    "pilot": pilot,
                    "family": family,
                    "query": query,
                    "arm": arm,
                    "trace": trace,
                    "call_id": row["call_id"],
                    "model": row["requested_model"],
                    "returned": row["returned_model"],
                    "attempt": calls[trace],
                    "prompt_tokens": usage.get("prompt_tokens"),
                    "completion_tokens": usage.get("completion_tokens"),
                    "reasoning_tokens": usage.get("reasoning_tokens"),
                    "total_tokens": usage.get("total_tokens"),
                    "latency_ms": response.get("latency_ms")
                    if response
                    else (
                        (
                            datetime.fromisoformat(row["settled_at"])
                            - datetime.fromisoformat(row["created_at"])
                        ).total_seconds()
                        * 1000
                        if row["settled_at"]
                        else None
                    ),
                    "estimated_ink": row["charged_ink_points"],
                    "actual_ink": None,
                    "status": row["status"],
                    "outcome": row["outcome"],
                    "verification": status,
                    "timestamp": row["created_at"],
                    "provider_id": row["provider_request_id"],
                    "template": row["prompt_template_version"],
                }
            )
    if entries:
        table(out / "model_usage.csv", entries)
    else:
        (out / "model_usage.csv").write_text(
            "pilot,family,query,arm,trace,call_id,model,returned,attempt,prompt_tokens,completion_tokens,reasoning_tokens,total_tokens,latency_ms,estimated_ink,actual_ink,status,outcome,verification,timestamp,provider_id,template\n",
            encoding="utf8",
        )
    return entries


def comparison(out, case, q, record, preflight, rows, metrics, provider):
    offer = record.get("offer") or preflight.get("offer", {})
    report = offer.get("report", {})
    plan = offer.get("plan", {})
    arms = record.get("arms", {})
    result = arms.get("E", {})

    def section(n, title, value):
        if value is None:
            value = "未运行"
        if not isinstance(value, str):
            value = (
                "~~~json\n" + json.dumps(value, ensure_ascii=False, indent=2) + "\n~~~"
            )
        return f"## {n:02d} {title}\n\n{value}"

    original = case["source"]
    body = [f"# {case['title']} · {q['id']}"]
    body.extend(
        [
            section(1, "原始全文", original),
            section(2, "用户查询", q["query"]),
            section(3, "文章特征", report.get("features")),
            section(4, "诊断", report.get("problem_diagnoses")),
            section(5, "策略召回", report.get("candidate_strategy_pool")),
            section(6, "选择", report.get("selected_strategies")),
            section(7, "未选及原因", report.get("rejection_reasons")),
            section(8, "原子操作", plan.get("slots")),
            section(9, "计划", plan),
        ]
    )
    body.append(section(10, "实际提示词", [p["request"] for p in provider] or None))
    body.append(
        section(11, "模型原始可见返回", [p["response"] for p in provider] or None)
    )
    for n, arm in enumerate("BCD", 12):
        body.append(section(n, arm + " 组原始优化全文", arms.get(arm, {}).get("raw")))
    rounds = result.get("rounds", [])
    body.append(
        section(
            15,
            "E 组逐轮全文",
            "\n\n".join(
                f"### 第 {r['round']} 轮\n\n"
                + (r.get("outcome", {}).get("text") or r.get("status", "无候选"))
                for r in rounds
            )
            or None,
        )
    )
    body.append(
        section(
            16,
            "最终保留文章",
            "\n\n".join(
                "### " + arm + "\n\n" + a["retained"]
                for arm, a in arms.items()
                if arm != "A" and a.get("retained")
            )
            or None,
        )
    )
    diffs = []
    for arm, a in arms.items():
        if a.get("raw"):
            diffs.append(
                "### "
                + arm
                + "\n\n~~~diff\n"
                + "\n".join(
                    unified_diff(
                        original.splitlines(), a["raw"].splitlines(), lineterm=""
                    )
                )
                + "\n~~~"
            )
    body.append(section(17, "逐段对照", "\n\n".join(diffs) or None))
    body.append(
        section(
            18,
            "原文与授权事实",
            {
                "source": case["fact_inventory"],
                "approved": case["facts"],
                "locked": case["frozen"],
                "added": {
                    k: v.get("audit", {}).get("unsupported_candidate_claims")
                    for k, v in arms.items()
                    if v.get("audit")
                },
            },
        )
    )
    body.append(
        section(
            19,
            "事实核验",
            {
                k: {
                    "audit": v.get("audit"),
                    "wp13": v.get("execution", {}).get("verification"),
                }
                for k, v in arms.items()
                if k != "A"
            }
            or None,
        )
    )
    body.append(section(20, "检索结果", rows))
    body.append(section(21, "收益与成本", metrics))
    body.append(
        section(
            22,
            "失败或停止原因",
            {k: v.get("reason") or v.get("status") for k, v in arms.items() if k != "A"}
            or None,
        )
    )
    path = out / "10_完整文章优化对照" / (case["id"] + "-" + q["id"] + ".md")
    markdown(path, "\n\n".join(body))
    return path.relative_to(out).as_posix()


def run(out, old, *, experiment=None):
    experiment = experiment or out
    roots = [
        ("002", old / RESULTS),
        ("003", experiment / LIVE),
        ("joint", experiment / JOINT),
        ("special", experiment / SPECIAL),
        ("review", experiment / REVIEW),
        ("provider-recheck", out / "19_自动化测试/provider-recheck"),
        ("full-budget-probe", out / "19_自动化测试/full-budget-probe"),
    ]
    usage = use_log(out, roots)
    cases = checked()
    rows = []
    outcomes = []
    links = []
    actions = []
    round_counts = Counter()
    failures = []
    evaluations = []
    for pilot, corpus, folder, ready, ranking in (
        (
            "002",
            checked_cases(),
            old / RESULTS,
            old / PREPARED,
            old / "12_检索与证据覆盖",
        ),
        (
            "003",
            cases,
            experiment / LIVE,
            experiment / READY,
            experiment / "13_检索评价",
        ),
        (
            "joint",
            cases,
            experiment / JOINT,
            experiment / JOINT_READY,
            experiment / "13_检索评价",
        ),
    ):
        ledger = saved(folder / "ledger.json") or []
        for case in corpus:
            key = case["id"]
            retrieval = saved(ranking / (key + ".json"))["rows"]
            if pilot == "002":
                retrieval = [
                    r
                    | {"family": key, "population": "FROZEN_ENGINEERING", "focus": True}
                    for r in retrieval
                ]
            elif pilot == "joint":
                retrieval = [
                    r | {"arm": r["arm"][1:]}
                    for r in retrieval
                    if r["arm"].startswith("J") or r["arm"] == "A"
                ]
            if pilot != "joint":
                rows.extend(r | {"pilot": pilot} for r in retrieval)
            queries = (
                case["questions"]
                if pilot == "002"
                else [
                    {
                        "id": case["focus"] if pilot == "003" else "joint",
                        "query": (
                            saved(next((ready / key).glob("*/result.json"))) or {}
                        )["query"],
                    }
                ]
            )
            for q in queries:
                path = Path(key) / q["id"] / "result.json"
                record = (
                    saved(folder / path) or saved(retry_backup(folder / path)) or {}
                )
                preflight = saved(ready / path) or {}
                arms = record.get("arms", {})
                if not record:
                    directory = (folder / path).parent
                    failure = saved(directory / "setup-failure.json") or saved(
                        directory.parent / "setup-failure.json"
                    )
                    if failure:
                        arms.update({arm: failure for arm in "BCDE"})
                    for arm in "BC":
                        if item := saved(directory / f"{arm}.json"):
                            arms[arm] = item
                    record["arms"] = arms
                source = case["source"]
                subset = [
                    r
                    for r in retrieval
                    if primary(r) and (q["id"] == r["query_id"] or pilot == "joint")
                ]
                baseline = [
                    r["full_rule_supported"]
                    for r in subset
                    if r["arm"] == "A" and r["population"] != "AUTHORIZED_ONLY"
                ]
                base_support = mean(baseline) if baseline else None
                metrics = []
                for arm in "ABCDE":
                    item = arms.get(arm, {})
                    status = item.get("status", "PASS" if arm == "A" else "NOT_RUN")
                    raw = item.get("raw")
                    delivered = item.get("retained", source if arm == "A" else None)
                    score = evaluation(case, q, arm, item, retrieval, ledger)
                    if pilot == "joint":
                        for stage in ("raw", "delivered"):
                            selected = [
                                r
                                for r in subset
                                if r["population"] == "SOURCE"
                                and r["arm"] == arm
                                and r["artifact"] == stage
                            ]
                            score[stage + "_support"] = (
                                mean(r["full_rule_supported"] for r in selected)
                                if selected
                                else None
                            )
                            score[stage + "_independent_net"] = None
                    result = {
                        "pilot": pilot,
                        "family": key,
                        "industry": case["industry"],
                        "query": q["id"],
                        "arm": arm,
                        "status": status,
                        "reason": item.get("reason"),
                        "raw_complete": bool(raw),
                        "retained_original": delivered == source
                        if delivered is not None
                        else None,
                        "raw_chars": len(raw) if raw else None,
                        "delivered_chars": len(delivered) if delivered else None,
                        **score,
                    }
                    outcomes.append(result)
                    metrics.append(result)
                    if status in {"BLOCKED", "FAILED", "REVIEW_REQUIRED"}:
                        failures.append(result)
                    if arm == "E" and item:
                        stages = item.get("rounds", [])
                        changed = 0
                        prior = source
                        for stage in stages:
                            body = stage.get("outcome", {}).get("text")
                            if body and body != prior:
                                changed += 1
                                prior = body
                        round_counts[str(min(changed, 3))] += 1
                        if changed and delivered != prior:
                            round_counts["rollback"] += 1
                        if stages:
                            end = stages[-1]
                            reason = end.get("status") or (
                                "verification_stop"
                                if not end["outcome"]["can_continue"]
                                else "gain_stop"
                                if end["score"]["net"] is None
                                or end["score"]["net"] <= end.get("prior_best_net", 0)
                                else "round_limit"
                            )
                            round_counts[reason] += 1
                        save(
                            out
                            / "12_多轮动态规划轨迹"
                            / pilot
                            / key
                            / (q["id"] + ".json"),
                            item,
                        )
                    if arm in ("D", "E"):
                        executed = (
                            [item.get("execution", {})]
                            if arm == "D"
                            else [
                                s.get("outcome", {})
                                for s in item.get("rounds", [])
                                if s["round"] > 1
                                or item.get("rounds", [])[0]
                                .get("outcome", {})
                                .get("receipt", {})
                                .get("trace_id")
                                != arms.get("D", {})
                                .get("execution", {})
                                .get("receipt", {})
                                .get("trace_id")
                            ]
                        )
                        for run in executed:
                            receipt = run.get("receipt", {})
                            if receipt.get("is_mock"):
                                raise ValueError("Unexpected mock execution.")
                            for patch in receipt.get("patches", []):
                                actions.append(
                                    {
                                        "pilot": pilot,
                                        "family": key,
                                        "industry": case["industry"],
                                        "query": q["id"],
                                        "arm": arm,
                                        "operation": patch["operation_id"],
                                        "strategy": patch["strategy_id"],
                                        "trace": receipt["trace_id"],
                                        "model": next(
                                            (
                                                a["returned_model"]
                                                for c in receipt["calls"]
                                                if c["step_order"]
                                                == patch["step_order"]
                                                for a in c["attempts"]
                                                if a.get("returned_model")
                                            ),
                                            None,
                                        ),
                                        "changed": patch["before"] != patch["after"],
                                        "wp13": run["can_continue"],
                                        "retained": bool(
                                            delivered and patch["after"] in delivered
                                        ),
                                        "raw_gain": None
                                        if score["raw_support"] is None
                                        or base_support is None
                                        else float(score["raw_support"]) - base_support,
                                        "final_gain": None
                                        if score["delivered_support"] is None
                                        or base_support is None
                                        else float(score["delivered_support"])
                                        - base_support,
                                        "risk": run["proof"],
                                    }
                                )
                    if raw:
                        evaluations.append(
                            {
                                "pilot": pilot,
                                "family": key,
                                "query": q["id"],
                                "arm": arm,
                                "audit": item.get("audit"),
                                "wp13": item.get("execution", {}).get("verification"),
                                "raw": raw,
                                "delivered": delivered,
                            }
                        )
                if pilot != "joint":
                    traces = {
                        e["call_id"]
                        for e in usage
                        if e["pilot"] == pilot
                        and e["family"] == key
                        and e["query"] == q["id"]
                    }
                    provider = [
                        saved(folder / key / ("provider-" + t + ".json"))
                        for t in sorted(traces)
                        if (folder / key / ("provider-" + t + ".json")).exists()
                    ]
                    path = comparison(
                        out, case, q, record, preflight, subset, metrics, provider
                    )
                    links.append(
                        f"- [{case['industry']} · {key} · {q['id']}](<{path}>)"
                    )
    table(out / "experiment_results.csv", outcomes)
    table(
        out / "09_五组真实实验/results.csv",
        [v for v in outcomes if v["pilot"] == "003"],
    )
    table(
        out / "02_Pilot002真实模型运行结果/results.csv",
        [v for v in outcomes if v["pilot"] == "002"],
    )
    table(
        out / "15_联合查询优化实验/results.csv",
        [v for v in outcomes if v["pilot"] == "joint"],
    )
    markdown(
        out / "article_comparison.md",
        "# 全文与逐题记录\n\n每份按 22 项记录原文、实际决策、生成及复核。未执行的内容标为未运行。\n\n"
        + "\n".join(links),
    )
    save(out / "11_事实与语义核验/candidates.json", evaluations)
    save(out / "12_多轮动态规划轨迹/counts.json", dict(round_counts))
    save(out / "16_失败案例/failures.json", failures)
    save(out / "14_收益与成本分析/operations.json", actions)
    table(out / "13_检索评价/observations.csv", rows)
    summarize(out, rows)
    pairs(out, rows)
    diagnostic(out)
    return outcomes, usage, actions, rows


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("old", type=Path)
    args = p.parse_args()
    run(args.out, args.old)
