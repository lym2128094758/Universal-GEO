"""Package the existing paid batches without moving their recovery state."""

import argparse
from collections import Counter, defaultdict
from decimal import Decimal
from pathlib import Path
from shutil import copy2, copytree, ignore_patterns

from scripts.geo_delivery_archive import STANDARD, archive, desktop_path
from scripts.geo_model002_r1_delivery import package
from scripts.geo_model002_r1_report import markdown
from scripts.geo_model002_r1_run import save, saved
from scripts.geo_model002_r2_delivery import stage
from scripts.geo_model002_r2_report import read_csv
from scripts.geo_model002_r2_run import JOINT, LIVE, REVIEW, SPECIAL

RELEASE = "GEO-MODEL-002-R2-HOTFIX"
SOURCE_DIR = "20_完整脱敏源码与复现程序"


def industry_examples(out, outcomes):
    groups = defaultdict(list)
    for row in outcomes:
        if row["pilot"] != "joint":
            groups[row["pilot"], row["family"], row["query"]].append(row)
    examples = defaultdict(list)
    for (_, family, query), group in groups.items():
        score = sum(row["raw_complete"] == "True" for row in group)
        strategy = any(
            row["arm"] == "D" and row["raw_complete"] == "True" for row in group
        )
        approved = any(
            row["arm"] == "D"
            and row["status"] == "PASS"
            and row["raw_complete"] == "True"
            for row in group
        )
        states = "，".join(f"{row['arm']} {row['status']}" for row in group)
        examples[group[0]["industry"]].append(
            (score, approved, strategy, family, query, states)
        )
    lines = []
    for industry, rows in sorted(examples.items()):
        _, _, _, family, query, states = max(rows)
        lines.append(
            f"- [{industry} · {family} · {query}](<10_完整文章优化对照/{family}-{query}.md>)，{states}"
        )
    markdown(out / "六行业真实全文对照.md", "# 六行业全文对照\n\n" + "\n".join(lines))


def export(out, old, pilot, *, bundle):
    out.mkdir(parents=True, exist_ok=True)
    ignore = ignore_patterns(
        ".objects", "*.sqlite3", "*.sqlite3-shm", "*.sqlite3-wal", "*.pending"
    )
    for folder in (LIVE, JOINT, REVIEW, SPECIAL, "13_检索评价"):
        source = pilot / folder
        if source.exists():
            copytree(source, out / folder, dirs_exist_ok=True, ignore=ignore)
    for filename in ("annotation_review.xlsx", "GEO-MODEL-002-R1实验数据质量审计.md"):
        source = pilot / filename
        if source.is_file():
            copy2(source, out / filename)

    stage(out, old, experiment=pilot, release=RELEASE)
    summary = saved(out / "acceptance.json")
    usage = read_csv(out / "model_usage.csv")
    outcomes = read_csv(out / "experiment_results.csv")
    acknowledged = sum(bool(row["returned"]) for row in usage)
    missing = Counter(row["pilot"] for row in outcomes if row["status"] == "NOT_RUN")
    issues = Counter(row["outcome"] for row in usage if row["outcome"] != "completed")
    quota = saved(out / "19_自动化测试/full-budget-probe/provider-diagnosis.json")
    blocked = bool(quota and quota["quota"] and quota["http"] == 429)
    known_tokens = sum(int(row["total_tokens"] or 0) for row in usage)
    known_ink = sum(Decimal(row["estimated_ink"] or "0") for row in usage)
    summary.update(
        provider_responses=acknowledged,
        missing_cells=dict(missing),
        provider_issues=dict(issues),
        provider_full_budget_diagnosis=quota,
        known_total_tokens=known_tokens,
        known_estimated_ink=float(known_ink),
    )
    full_by_pilot = {
        pilot_name: sum(
            row["pilot"] == pilot_name
            and row["arm"] in "BCD"
            and row["raw_complete"] == "True"
            for row in outcomes
        )
        for pilot_name in ("002", "003", "joint")
    }
    summary["full_candidates_by_pilot"] = full_by_pilot
    save(out / "acceptance.json", summary)
    industry_examples(out, outcomes)
    if usage:
        state = "已收集真实回执" if acknowledged else "供应商尚未返回可确认的模型结果"
    else:
        state = "真实调用尚未开始"
    if blocked:
        state = "已取得 Pilot-002 真实全文，正式额度请求受供应商配额阻塞"
        summary["status"] = "BLOCKED_PROVIDER_QUOTA"
        save(out / "acceptance.json", summary)
    diagnosis = (
        "冷却后小额度复检通过，正式输出额度仍返回配额类 HTTP 429，未提供重试时间。"
        if blocked
        else ""
    )
    report = f"""# {RELEASE}

**{state}。** WP07 账本记录 {len(usage)} 条，确认返回目标模型 {acknowledged} 次。B/C 完整候选 {summary["complete_BC"]} 篇，D 完整候选 {summary["complete_D"]} 篇。已确认正文修改涉及 {summary["real_strategy_changes"]} 条策略及 {summary["real_operation_changes"]} 项操作。实际墨点以平台对账为准。

账本已知总量 {known_tokens:,} token，估算 {known_ink:,.4f} 墨点。HTTP 429 的原始失败保留。恢复只重开已确认拒绝且账本计费为零的调度尝试。已成功和待对账的请求沿用原记录。{diagnosis}

待运行分组 {dict(missing)}。供应商错误或待对账记录 {dict(issues)}。预注册的原文指标存在天花板，Pilot-002 查询和证据存在错配。两批结果用于工程验证。

B/C/D 完整候选按批次计数。Pilot-002 {full_by_pilot["002"]} 篇，Pilot-003 单目标 {full_by_pilot["003"]} 篇，联合查询 {full_by_pilot["joint"]} 篇。账本中的请求记录包含被拒绝的调用。正式对照的失败、缺稿及回退见逐篇结果。

- [六行业全文对照](六行业真实全文对照.md)
- [各臂状态和成本](experiment_results.csv)
- [逐请求账本](model_usage.csv)
- [原始与安全稿检索](<13_检索评价/metrics.csv>)
- [族级配对](<17_统计分析/paired.json>)
- [机器验收](acceptance.json)
- [原实验续跑路径与启动器](<{SOURCE_DIR}/README.md>)
"""
    markdown(out / "00_最终总报告.md", report)
    markdown(
        out / "GEO_05_项目进度总览.md",
        f"# Universal GEO · {RELEASE}\n\n{state}。已记录模型回执 {acknowledged} 次，B/C/D 完整候选合计 {summary['complete_BC'] + summary['complete_D']} 篇。源码提交 {summary['commit']}。",
    )
    markdown(
        out / SOURCE_DIR / "README.md",
        "# 一键执行与断点恢复\n\n"
        "在 PowerShell 7 中运行 scripts/Start-GEO-Model-002-R2.ps1。优先复用当前进程配置和之前通过 -SaveCredential 主动保存的当前用户 DPAPI 配置。密钥缺失时在终端隐藏输入。"
        "数据库覆盖模型、检索和打包全程。启动器结束时恢复环境并关闭自己启动的数据库。\n\n"
        f"Pilot-002 状态目录为 {old}。Pilot-003 状态目录为 {pilot}。保留这些目录、数据库和对象库以续跑。"
        "审查包用于只读复核。账本中的未决请求需与平台对账。\n\n"
        "开启 -ReportOnly 可重新整理已保存记录。正式实验通过第一个尚未执行的计划请求验证服务连通性。"
        "端砚配额恢复后，-ResumeRateLimited 仅允许一次明确拒绝且未扣费的恢复。原账本、失败回执和已支付成功请求保留。",
    )
    if bundle:
        package(out, release=RELEASE, source_dir=SOURCE_DIR)
        if acknowledged and (not missing or blocked):
            desktop = desktop_path()
            archive_root = Path("E:/GEO_Archive")
            updates = {
                STANDARD[0]: out / (RELEASE + "-review-bundle.zip"),
                STANDARD[1]: out / "00_最终总报告.md",
                STANDARD[4]: out / "GEO_05_项目进度总览.md",
            }
            options = {
                "updates": updates,
                "protect": {"geo.md", "GEO_Gemini调研资料"},
                "release": RELEASE,
            }
            preview = archive(desktop, archive_root, apply=False, **options)
            save(out / "归档预览.json", preview)
            if any(item["status"] == "ERROR" for item in preview["actions"]):
                raise RuntimeError("Desktop archive preview failed.")
            applied = archive(desktop, archive_root, apply=True, **options)
            save(out / "归档执行.json", applied)
            if any(item["status"] == "ERROR" for item in applied["actions"]):
                raise RuntimeError("Desktop archive failed.")
    print(state, flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    for name in ("out", "old", "pilot"):
        parser.add_argument(name, type=Path)
    parser.add_argument("--package", action="store_true")
    args = parser.parse_args()
    export(args.out, args.old, args.pilot, bundle=args.package)


if __name__ == "__main__":
    main()
