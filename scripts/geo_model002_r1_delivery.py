"""Produce a local, independently checked review bundle from Pilot-002 evidence."""

import argparse
import hashlib
import json
import subprocess
import tempfile
import zipfile
from collections import Counter
from pathlib import Path

from scripts.geo_model002_r1_run import save

RELEASE = "GEO-MODEL-002-R1"
ROOT = Path(__file__).resolve().parents[1]


def write_text(path, body):
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(body.rstrip() + "\n", encoding="utf8")


def write_report(out, summary, groups, rows):
    pilot = summary["pilot001"]
    baseline = next(
        row
        for row in groups
        if row["partition"] == "natural_holdout" and row["arm"] == "A"
    )
    observed = summary["external_attempts"]
    counts = summary["planned_strategies"]
    executed = Counter()
    approved = Counter()
    fixture_operations = set()
    fixture_verdicts = Counter()
    for group in ("模拟传输复验", "补充操作模拟", "自包含补充模拟"):
        for path in (out / "04_新增真实模型执行器" / group).glob("*/*/result.json"):
            outcome = json.loads(path.read_bytes())["arms"]["D"]
            fixture_verdicts[outcome["status"]] += 1
            fixture_operations.update(
                p["operation_id"]
                for p in outcome.get("execution", {})
                .get("receipt", {})
                .get("patches", [])
            )
    for path in (out / "10_真实模型请求与响应").glob("*/*/result.json"):
        result = json.loads(path.read_bytes())
        for arm in ("D", "E"):
            for stage in result["arms"][arm].get("rounds", []):
                if "outcome" in stage:
                    executed[
                        sum(
                            bool(r.get("outcome", {}).get("text"))
                            for r in result["arms"][arm]["rounds"]
                        )
                    ] += 1
                    break
            for patch in (
                result["arms"][arm]
                .get("execution", {})
                .get("receipt", {})
                .get("patches", [])
            ):
                approved[patch["strategy_id"]] += 1
    base = f"{baseline['support']:.1%}" if baseline["support"] is not None else "未测"
    tested = summary.get("regression", {})
    verified = f"{tested.get('passed', '待核对')} 项通过，历史 ID 保留 {tested.get('retained', '待核对')} 项"
    if observed:
        model_note = f"账本记录 {observed} 次请求尝试，{summary['live_queries_with_results']} 个查询有结果。已知墨点估算 {summary['estimated_known_ink_points']:.4f}。"
        comparison = "请按实际配对和缺失数据解读，见 14_统计分析/paired.json。"
    else:
        model_note = "当前会话没有端砚密钥，真实请求为 0，模型费用为 0。B、C、D、E 的真实结果均为 NOT_RUN。"
        comparison = "缺少真实候选与完整配对，无法判断。"
    status = "PARTIALLY_IMPLEMENTED"
    previous = (
        f"原文完整覆盖 {pilot['a_complete']}/{pilot['families']}，其中 {pilot['no_op_with_incomplete_a']} 个不完整样本为 NO_OP，只有 {pilot['eligible_primary_gain']} 个具备改善空间的已选槽位。"
        if pilot
        else "历史文件未定位。"
    )
    report = f"""# GEO-MODEL-002-R1 验收

**{status}**。{model_note}

Pilot-001 保留原始输入和结果。{previous}

Pilot-002 独立冻结 36 个虚构文章族，开发、挑战、自然留出各 12 族，每族两条查询。实库生成 {summary["postgres_approved_input_queries"]} 份决策，{summary["no_op"]} 份 NO_OP。选中策略次数为 {counts}。本地 E3 记录 {summary["e3_rows"]} 行，原文留出组结构切分、RRF、256 token 完整证据支持率为 {base}，覆盖 {baseline["observed_queries"]}/24 条查询。语义证据等级为独立保守规则，NLI 和人工金标均未运行。

## 十项验收问题

1. Pilot-001 的语义模板仅允许特定来源变体。摘要被重复保护排除，问答和自包含缺少前置，边界及其他操作缺有效目标。首段特征曾同时表示全文结论存在，R1 已单独观测正文结论。
2. 隔离开放槽覆盖 9 种正文策略。此批有 {len(counts)} 种入选，实际生成补丁的策略为 {len(approved)} 种。模拟传输生成补丁的不同操作共 {len(fixture_operations)} 项，候选处置计数为 {dict(fixture_verdicts)}。
3. 模型可在指定范围内拟写新表达，实库模拟传输已验证新句进入候选并转人工复核。真实模型表现见请求记录。
4. 系统根据原文、查询、授权事实和冻结规则生成不同计划。完整漏斗逐条列出资格与未选原因。
5. 单轮相对普通提示词。{comparison}
6. 多轮增量价值。{comparison} E 复用 D 首轮，实际修改轮数分布为 {dict(executed)}。
7. 重复摘要、事实损失、缺失条件和原文恢复已有回归门禁。局部文字重排和启发式得分仍有偏差风险。
8. 策略改善需要结合独立配对及安全结果。{comparison}
9. 结论重复、限定脱离主体、标题引入无依据承诺均有退化风险。实际退化须按原始稿和交付稿分开判定。
10. 本地证据覆盖、排序和费用不能推断开放平台引用、真实回答质量或因果提升。

## 工程验证

{verified}。迁移 {summary.get("migration", "0025_pilot002_query")}，提交 {summary.get("commit", "待提交")}。独立审查包按文件校验 SHA-256。成本估算依据上一轮费率，实际扣费以平台账单为准。原文和候选均用于隔离研究。

- [策略漏斗](<02_18条策略触发漏斗/funnel.csv>)
- [原子操作矩阵](<03_62项操作能力矩阵/operations.csv>)
- [原始与交付实验表](<08_Pilot002新增实验/experiment_results.csv>)
- [分组统计](<14_统计分析/arm_summary.csv>)
- [费用和待对账记录](<16_模型费用/usage.json>)
"""
    write_text(out / "00_最终总报告.md", report)
    save(
        out / "04_新增真实模型执行器" / "transport-summary.json",
        {
            "mode": "SIMULATED_TRANSPORT_ONLY",
            "operations": sorted(fixture_operations),
            "verdicts": dict(fixture_verdicts),
            "excluded_from_pilot": True,
        },
    )
    write_text(
        out / "GEO_05_项目进度总览.md",
        f"""# Universal GEO 进度

GEO-MODEL-002-R1 · {status}

{model_note}

实库完成 36 族、72 条查询的诊断和计划。{verified}。迁移 0025_pilot002_query，提交 {summary.get("commit", "待提交")}。

已实现开放槽、独立保守核验、持久请求账本及多轮收益比较。模拟验证覆盖受控新表达、拒绝越权、断点回放和安全检查点。研究配置与 S0–S13 正式生命周期分离。独立 NLI、真实模型对照和开放平台实验按实测状态单列。
""",
    )
    write_text(
        out / "README.md",
        "# GEO-MODEL-002-R1\n\n[总报告](00_最终总报告.md) · [机器验收](acceptance.json) · [一键执行](<20_一键执行与断点恢复说明/README.md>)",
    )
    save(out / "13_多轮逐步收益变化" / "round-counts.json", dict(executed))
    save(
        out / "15_失败案例" / "status-counts.json",
        dict(Counter(row["status"] for row in rows)),
    )


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def package(out, *, release=RELEASE, source_dir="18_完整脱敏源码"):
    commit = subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()
    source = out / source_dir / "universal-geo-source.zip"
    package_name = release + "-review-bundle.zip"
    acceptance = json.loads((out / "acceptance.json").read_bytes())
    if acceptance.get("commit") and acceptance["commit"] != commit:
        raise ValueError("Source revision differs from the acceptance record.")
    source.parent.mkdir(exist_ok=True)
    subprocess.run(
        ["git", "archive", "--format=zip", f"--output={source}", commit],
        cwd=ROOT,
        check=True,
    )
    with zipfile.ZipFile(source) as archive:
        assert archive.testzip() is None
        filenames = {name for name in archive.namelist() if not name.endswith("/")}
        tracked = set(
            subprocess.check_output(
                [
                    "git",
                    "-c",
                    "core.quotePath=false",
                    "ls-tree",
                    "-r",
                    "--name-only",
                    commit,
                ],
                cwd=ROOT,
            )
            .decode()
            .splitlines()
        )
        if tracked != filenames or any(
            set(Path(name).parts) & {".env", ".git", ".venv"} for name in filenames
        ):
            raise ValueError("Invalid source archive.")
    excluded = {
        package_name,
        "SHA256SUMS.txt",
        "独立审查包校验.json",
        "归档预览.json",
        "归档执行.json",
    }
    files = {
        path.relative_to(out).as_posix(): path
        for path in sorted(out.rglob("*"))
        if path.is_file()
        and path.name not in excluded
        and not path.name.endswith(
            (".pending", ".sqlite3", ".sqlite3-wal", ".sqlite3-shm")
        )
        and ".objects" not in path.parts
    }
    hashes = {name: sha(path) for name, path in files.items()}
    sums = out / "SHA256SUMS.txt"
    write_text(sums, "".join(f"{value}  {name}\n" for name, value in hashes.items()))
    target = out / package_name
    temp = target.with_suffix(".pending")
    with zipfile.ZipFile(temp, "w", zipfile.ZIP_DEFLATED) as archive:
        for name, path in files.items():
            archive.write(path, name)
        archive.write(sums, sums.name)
    with (
        tempfile.TemporaryDirectory(prefix="geo-r1-check-") as directory,
        zipfile.ZipFile(temp) as archive,
    ):
        assert archive.testzip() is None
        if set(archive.namelist()) != set(hashes) | {sums.name}:
            raise ValueError("Incomplete bundle.")
        archive.extractall(directory)
        extracted = Path(directory)
        for name, value in hashes.items():
            if sha(extracted / name) != value:
                raise ValueError(f"Hash mismatch: {name}")
        with zipfile.ZipFile(extracted / source.relative_to(out)) as inner:
            assert inner.testzip() is None
        (extracted / "00_最终总报告.md").read_text(encoding="utf8")
    temp.replace(target)
    save(
        out / "独立审查包校验.json",
        {
            "status": "PASS",
            "files": len(files),
            "source_files": len(tracked),
            "commit": commit,
            "sha256": sha(target),
        },
    )
    print(f"Verified {len(files)} artifacts and {len(tracked)} source files.")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    package(parser.parse_args().output)


if __name__ == "__main__":
    main()
