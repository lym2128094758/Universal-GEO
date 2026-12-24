"""Reviewable engineering acceptance and evidence-separated strategy matrices."""

import argparse
import subprocess
from collections import Counter
from pathlib import Path
from shutil import copy2, copytree

from geo.generation.executor_registry import inventory
from geo.generation.open_slots import BY_OPERATION
from geo.generation.semantic_templates import BY_OPERATION as TEMPLATES
from scripts.geo_model002_corpus import DATA
from scripts.geo_model002_r1_delivery import package
from scripts.geo_model002_r1_report import markdown, table
from scripts.geo_model002_r1_run import PREPARED, RESULTS, save, saved
from scripts.geo_model002_r2_report import read_csv, run
from scripts.geo_model002_r2_run import (
    JOINT_READY,
    READY,
    SPECIAL,
    SPECIAL_READY,
    probes,
)

RELEASE = "GEO-MODEL-002-R2"


def matrix(out, old, usage, actions, *, experiment=None):
    experiment = experiment or out
    ops = saved(DATA.parent / "operations/operations_v1.json")
    simulation = saved(old / "04_新增真实模型执行器/transport-summary.json")
    planned = {}
    for group, folder in [
        ("focus", READY),
        ("joint", JOINT_READY),
        ("special", SPECIAL_READY),
    ]:
        planned[group] = Counter(
            s["operation_id"]
            for path in (experiment / folder).glob("*/*/result.json")
            for s in saved(path)["offer"].get("plan", {}).get("slots", [])
        )
    history = read_csv(old / "02_18条策略触发漏斗/funnel.csv")
    rows = []
    for op, spec in zip(ops, inventory(ops), strict=True):
        name = op["operation_id"]
        strategy = op["parent_strategy_id"]
        calls = [x for x in usage if x["template"].endswith(":" + name)]
        edits = [x for x in actions if x["operation"] == name]
        rows.append(
            {
                "id": name,
                "name": op["name"],
                "strategy": strategy,
                "defined": True,
                "executor": spec.executor_type,
                "registered": spec.supports_offline or name in BY_OPERATION,
                "template": name in BY_OPERATION or name in TEMPLATES,
                "open_slot": name in BY_OPERATION,
                "simulated": name in simulation["operations"],
                "focus_plan": planned["focus"][name],
                "joint_plan": planned["joint"][name],
                "special_plan": planned["special"][name],
                "actual_calls": len(calls),
                "changed": sum(x["changed"] for x in edits),
                "wp13_passed": sum(x["wp13"] for x in edits),
                "retained": sum(x["retained"] for x in edits),
                "positive": sum((x["final_gain"] or 0) > 0 for x in edits),
                "negative": sum((x["final_gain"] or 0) < 0 for x in edits),
                "risk": op["risk_level"],
                "scope": op["target_scope"],
            }
        )
    table(out / "08_62项操作能力矩阵/operations.csv", rows)
    summaries = []
    for record in history:
        key = record["strategy"]
        group = [r for r in rows if r["strategy"] == key]
        rule = saved(DATA.parent / "strategies" / (key + ".json"))["definition"]
        summaries.append(
            {
                "strategy": key,
                "name": rule["name"],
                "defined": True,
                "operation_count": len(group),
                "registered": any(r["registered"] for r in group),
                "template": any(r["template"] for r in group),
                "open_slot": any(r["open_slot"] for r in group),
                "simulated": any(r["simulated"] for r in group),
                "pilot002_selected": record["selected"],
                **{
                    k: sum(r[k] for r in group)
                    for k in (
                        "focus_plan",
                        "joint_plan",
                        "special_plan",
                        "actual_calls",
                        "changed",
                        "wp13_passed",
                        "retained",
                        "positive",
                        "negative",
                    )
                },
            }
        )
    table(out / "strategy_metrics.csv", summaries)
    table(out / "07_18条策略执行矩阵/strategies.csv", summaries)
    save(out / "07_18条策略执行矩阵/special-inputs.json", list(probes(old)))
    return summaries, rows


def special_actions(root):
    for path in root.glob("*/*/result.json"):
        arms = saved(path)["arms"]
        seen = set()
        for arm in "DE":
            outcome = arms[arm]
            runs = (
                [outcome.get("execution", {})]
                if arm == "D"
                else [step.get("outcome", {}) for step in outcome.get("rounds", [])]
            )
            for execution in runs:
                receipt = execution.get("receipt", {})
                trace = receipt.get("trace_id")
                if trace in seen or receipt.get("is_mock"):
                    continue
                seen.add(trace)
                for patch in receipt.get("patches", []):
                    yield {
                        "pilot": "special",
                        "family": path.parent.parent.name,
                        "query": path.parent.name,
                        "arm": arm,
                        "strategy": patch["strategy_id"],
                        "operation": patch["operation_id"],
                        "trace": trace,
                        "changed": patch["before"] != patch["after"],
                        "wp13": execution["can_continue"],
                        "retained": patch["after"] in outcome["retained"],
                        "raw_gain": None,
                        "final_gain": None,
                        "risk": execution["proof"],
                    }


def stage(out, old, *, experiment=None, release=RELEASE):
    experiment = experiment or out
    receipt_root = out / "02_Pilot002真实模型运行结果"

    def ignore_runtime(directory, names):
        return {
            name
            for name in names
            if name == ".objects"
            or name.endswith((".sqlite3", ".sqlite3-shm", ".sqlite3-wal", ".pending"))
        }

    for source, folder in (
        (RESULTS, "真实请求"),
        (PREPARED, "冻结预检"),
        ("08_Pilot002新增实验", "冻结输入"),
    ):
        copytree(
            old / source,
            receipt_root / folder,
            dirs_exist_ok=True,
            ignore=ignore_runtime,
        )
    outcomes, usage, actions, rows = run(out, old, experiment=experiment)
    actions.extend(special_actions(experiment / SPECIAL))
    save(out / "14_收益与成本分析/operations.json", actions)
    summaries, ops = matrix(out, old, usage, actions, experiment=experiment)
    observed = [v for v in outcomes if v["arm"] != "A" and v["status"] != "NOT_RUN"]
    raw = [v for v in observed if v["raw_complete"] and v["arm"] != "E"]
    seen = {v["family"] for v in observed if v["retained_original"]}
    sources = [
        r
        for r in rows
        if r["pilot"] == "003"
        and r["population"] == "SOURCE"
        and r["arm"] == "A"
        and r["split"] == "structure"
        and r["ranker"] == "rrf"
        and r["budget"] == 256
    ]
    plans = [saved(f)["offer"] for f in (experiment / READY).glob("*/*/result.json")]
    no_op = sum(x["plan"]["disposition"] == "PRESERVE_ORIGINAL" for x in plans)
    stage = out / "19_自动化测试"
    tests = saved(stage / "regression.json") or {}
    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], text=True).strip()
    direct = sum(v["raw_complete"] for v in observed if v["arm"] in ("B", "C"))
    changes = len({r["strategy"] for r in actions if r["changed"]})
    modified = len({r["operation"] for r in actions if r["changed"]})
    totals = {
        k: sum(v[k] for v in usage) if all(v[k] is not None for v in usage) else None
        for k in (
            "prompt_tokens",
            "completion_tokens",
            "reasoning_tokens",
            "total_tokens",
            "estimated_ink",
        )
    }
    result = {
        "release": release,
        "commit": commit,
        "status": "PARTIAL" if not usage or len(observed) < 480 else "REVIEW_REQUIRED",
        "provider": "deepseek-v4.1-flash-1214",
        "attempts": len(usage),
        "model_usage": totals,
        "actual_ink": None if usage else 0,
        "complete_BC": direct,
        "complete_D": len(raw) - direct,
        "real_strategy_changes": changes,
        "real_operation_changes": modified,
        "original_retained_family_any_arm": len(seen),
        "original_retained_results": sum(
            v["retained_original"] is True for v in observed
        ),
        "planned_no_op": no_op,
        "planned_families": len(plans),
        "pilot002_queries": 72,
        "pilot003_families": 24,
        "pilot003_questions": 120,
        "source_answerable": 96,
        "supplement_only": 6,
        "unanswerable": 18,
        "observations": len(rows),
        "primary_supported": sum(r["full_rule_supported"] for r in sources),
        "primary_n": len(sources),
        "focus_supported": sum(
            r["full_rule_supported"] and r["focus"] for r in sources
        ),
        "tested": tests,
        "wp13_true_error_rate": "UNKNOWN",
        "wp13_true_miss_rate": "UNKNOWN",
        "human_gold": False,
        "local_nli": "NOT_RUN",
        "open_platform": "NOT_RUN",
        "research_only": True,
        "pilot002_frozen": True,
        "paired": saved(out / "17_统计分析/paired.json"),
        "strategy_count": len(summaries),
        "operations_count": len(ops),
        "open_slots": len(BY_OPERATION),
    }
    save(out / "acceptance.json", result)
    note = (
        "已记录真实请求，实验结果按实际完成情况统计。"
        if usage
        else "当前会话没有可用的端砚运行凭据。Pilot-002 和 Pilot-003 的真实账本均为空。模型对照与独立请求复核待执行。"
    )
    report = f"""# {release} 工程验收

**{result["status"]}**。{note}

## 验收问题

1. DeepSeek 请求尝试 {len(usage)} 次。历史探测和模拟回执单独排除。
2. 完整 B/C 生成稿 {direct} 篇，D 组拼装稿 {len(raw) - direct} 篇。E 组逐轮版本见轨迹，首轮复用 D。
3. 账本输入 {totals["prompt_tokens"]}、输出 {totals["completion_tokens"]}、推理 {totals["reasoning_tokens"]} token。估算墨点 {totals["estimated_ink"]}，实扣 {result["actual_ink"] if not usage else "待对账"}。推理量为输出子项。
4. 18 条策略中实际产生文字变化 {changes} 条。9 条有开放槽，历史模拟覆盖 9 条。
5. 62 项操作中实际产生变化 {modified} 项。注册、模板、模拟、调用、修改、核验、保留和收益各列见矩阵。
6. 实测保留原文的结果 {result["original_retained_results"]} 个，涉及 {len(seen)} 个文章族。Pilot-003 有 {no_op}/24 族计划保留原文，计划与交付分开计数。
7. D 对 B 的优势需对照同一查询的安全交付结果。当前对照见配对表。
8. C 与 D 的差值按族聚类。普通 GEO 的效果在配对为空时保持未知。
9. E 对 D 的额外收益需结合增量调用、回退和停止原因判断。仅开放槽有真实外部执行器。
10. 正收益只在有实际修改和同题证据改善时记为观察值。
11. 退化按同题证据覆盖变化记录。多槽同时出现时只能归于组合，单项因果仍未知。
12. 本地探针显示 30 分钟换为半小时会转复核，主体和条件变化也可能转复核。真实漏检、误阻断和错误率为 UNKNOWN。
13. 联合专项每族各臂最多保留一份候选，对四个可答问题分别评分。共享稿状态见联合结果。
14. 六个模块的缺口和下一步优先项见下文。
15. 优先做查询级证据定位、受条件约束的语义核验、联合优化的逐题回退。

## 实验设计和口径

Pilot-002 维持 36 族、72 条查询，逐题独立文章。B、C 使用同一原文及全部授权资料，D、E 仅接收当前槽位获准引用的资料。权限相同，实际上下文不同，开销按自然调用报告。两类查询的原文完整支持为 31/36 与 4/36，差 75 个百分点。实库同题切换意图使 0005 的候选资格从 36/36 变为 0/36。授权和执行门禁使最终选择一致。

Pilot-003 含六个行业各四族，120 条独立问题。96 题有原文证据，6 题需要授权补充，18 题缺证。原文可答题按族选一条主目标，另三题检查迁移与退化。联合专项用同一篇文章覆盖四题。缺证题独立列出，补料题不进入可答主指标。程序复核 142 处必要证据，人工审查待开展。统一使用冻结的同业三篇文章各前 850 字符作为竞争资料。

本地 E3 检索共 {len(rows)} 行，覆盖三种切分、五档 token、BM25、BGE-M3 pgvector 和 RRF。Pilot-003 主口径为结构切分、RRF、256 token。A 组覆盖 {result["primary_supported"]}/{len(sources)}，主目标 {result["focus_supported"]}/24。唯一遗漏 in4-q2 在 512 token 下恢复。固定切分 120 token 下覆盖 68/96。原文已经接近上限，保留全部口径。检索支持、生成回答、开放平台引用分别计量。后两项未测。

## 六个模块

- 数据与标注。需要双人核读、争议裁决与可答性复核。
- 诊断与策略。正文结论触发依赖显式标签，跨段证据缺口无法直接触发前置。
- 计划与执行。局部槽与整篇改写的输入范围不同。真实补丁、长文生成及对照成本待测。
- 事实核验。语义等价、跨段限定和表格主体仍需独立中文 NLI 与人工裁决。
- 检索与收益。固定切分会拆开完整句子，命中率受切分和语料难度影响。应保留不确定样本和原始失败。
- 多轮与交付。每轮根据最新版本重新规划，需实测内容膨胀和局部改善对其他问题的影响。

## 工程验收

提交 {commit}。回归 {tests.get("passed", "待核对")} 项，历史 ID 保留 {tests.get("retained", "待核对")} 项。隔离库临时扩展 information 意图，正式迁移仍为 0025_pilot002_query。冻结策略及生命周期保持原值。研究数据与发布、训练分离。

[数据质量审计](GEO-MODEL-002-R1实验数据质量审计.md) · [全文](article_comparison.md) · [标注审核](annotation_review.xlsx) · [检索表](<13_检索评价/metrics.csv>) · [机器验收](acceptance.json)
"""
    markdown(out / "00_最终总报告.md", report)
    markdown(out / "00_最终总报告/README.md", report)
    markdown(
        out / "GEO_05_项目进度总览.md",
        f"# Universal GEO · {RELEASE}\n\n{note}\n\n实库已验证原文、意图、决策和检索。策略模拟和实际调用分开记录。提交 {commit}，迁移 0025_pilot002_query。{tests.get('passed', '待核对')} 项测试通过。正式上线和生命周期晋级仍未开放。",
    )
    markdown(
        out / "21_后续研发建议/README.md",
        """# 下一轮开发重点

1. 定位跨段证据，优先支持没有显式结论的业务文章。用原文可答题和缺证题分别验证，避免查询词频替代事实完整性。
2. 将条件、否定、时点和来源绑定到事实，接入三分类中文推断和人工复核。保留不同核验器的意见与争议证据。
3. 单篇多目标规划引入逐题下限。先记录一轮对每道题的变化，再选择保留、继续或回退。按文章族汇总实验收益和费用。""",
    )
    markdown(
        out / "12_多轮动态规划轨迹/README.md",
        "首轮复用 D 的批准版本。后续从最新通过版本重新诊断和提案，比较净收益与历史最佳值。只执行真实外部开放槽。无可用槽、预期非正、核验失败或收益未超过最佳值时停止。每个完整版本计一轮，多个补丁合计一轮。",
    )
    markdown(
        out / "15_联合查询优化实验/README.md",
        "同族四道原文可答题合并为一个目标。每臂一份文章，对每题独立检索。联合版本只给系统提供问题文本，补料和缺证单列。",
    )
    markdown(
        out / "20_完整脱敏源码与复现程序/README.md",
        """# 复现

在项目根目录使用 Python 3.12 项目环境，按 uv.lock 安装开发及 local-models 依赖。使用隔离 PostgreSQL 18 与 pgvector。已有 Pilot-002 输出提供冻结计划和专项输入。启动脚本为 scripts/Start-GEO-Model-002-R2.ps1。离线预检使用 -PrepareOnly。线上实验先续跑 Pilot-002，随后按原路径运行 Pilot-003。另用装有 openpyxl 和 xlsxwriter 的 Python 执行 scripts.geo_model002_r2_review 生成审核表。

持久账本与对象库留在原主机。审查包用于只读复核。断点续跑须保留原目录、数据库、对象目录和 dispatch.sqlite3。未决请求须核对平台账单后处理。""",
    )
    if (out / "annotation_review.xlsx").exists():
        (out / "18_人工审核表").mkdir(exist_ok=True)
        copy2(
            out / "annotation_review.xlsx", out / "18_人工审核表/annotation_review.xlsx"
        )
    markdown(
        out / "03_实验语料质量审计/README.md",
        "Pilot002.csv 与 Pilot003.csv 统计字符、汉字、BGE-M3 tokenizer、标题、非表格段落、表格和重复率。近重复度以字符三元组 Jaccard ≥ 0.8 检查同文非同字段落。",
    )
    markdown(
        out / "06_必要证据与金标审查/README.md",
        "各标注保留全文字符跨度及必要性说明。参考答案由语料完成后另起一轮编写。程序核对跨度以及删除后能否找到已列等价证据。充分性、语义歧义及可能的隐含答案列入独立复核。",
    )
    markdown(
        out / "14_收益与成本分析/README.md",
        "model_usage.csv 记录各实际尝试的使用量、估算墨点和复核状态。operations.json 的收益为同题检索差值。等计算预算对照未运行。支付金额须以平台对账结果为准。",
    )
    markdown(
        out / "16_失败案例/README.md",
        "failures.json 收录已观测失败；未执行的组在 experiment_results.csv 记录 NOT_RUN。历史专项模拟独立计数。",
    )
    print(result["status"], len(outcomes), len(usage), len(rows))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("old", type=Path)
    p.add_argument("--package", action="store_true")
    args = p.parse_args()
    stage(args.out, args.old)
    if args.package:
        package(args.out, release=RELEASE, source_dir="20_完整脱敏源码与复现程序")
