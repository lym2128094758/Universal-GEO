"""Export all 62 programme capabilities with separate research and runtime status."""

import argparse
import csv
import json
from collections import Counter
from dataclasses import asdict
from pathlib import Path

from geo.generation.executor_registry import inventory

ROOT = Path(__file__).resolve().parents[1]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("research", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    items = json.loads(
        (ROOT / "configs/operations/operations_v1.json").read_text(encoding="utf-8")
    )
    runtime = {item.operation_id: item for item in inventory(items)}
    mapping = args.research / "machine_readable/operation_execution_mapping.csv"
    rows = list(csv.DictReader(mapping.read_text(encoding="utf-8-sig").splitlines()))
    assert set(runtime) == {row["operation_id"] for row in rows}
    combined = [
        {
            **asdict(runtime[row["operation_id"]]),
            "availability_status": runtime[row["operation_id"]].availability_status,
            "owner": row["owner_wp"],
            "research_execution_class": row["execution_class"],
            "research_executor": row["shared_executor_id"],
            "research_wave": row["mvp_wave"],
            "wp09_status": row["wp09_implementation_status"],
        }
        for row in rows
    ]
    statuses = Counter(row["availability_status"] for row in combined)
    enabled_count = len(
        {row["executor_id"] for row in combined if row["supports_offline"]}
    )
    args.output.mkdir(parents=True, exist_ok=True)
    artifact = args.output / "03_WP12B1实际执行器"
    artifact.mkdir(exist_ok=True)
    (artifact / "WP12_62项能力.json").write_text(
        json.dumps(
            {"statuses": statuses, "rows": combined}, ensure_ascii=False, indent=2
        ),
        encoding="utf-8",
    )
    summary = [
        "# WP12 执行器能力总表",
        "",
        (
            f"62 项原 ID，{enabled_count} 个登记的隔离实现或契约适配共享 ID。"
            " MOCK_INTERFACE_ONLY 必须由服务端提供测试响应，并受 WP11 槽位约束。"
        ),
        "",
        "| 原操作 ID | 所属模块 | 研究类别 | 冻结 WP09 状态 | 实际隔离状态 | WP12 ID | 生产 |",
        "| --- | --- | --- | --- | --- | --- | --- |",
        *[
            "| "
            + " | ".join(
                [
                    row["operation_id"],
                    row["owner"],
                    row["research_execution_class"],
                    row["wp09_status"],
                    row["availability_status"],
                    row["executor_id"],
                    "关闭",
                ]
            )
            + " |"
            for row in combined
        ],
    ]
    (args.output / "WP12_执行器能力总表.md").write_text(
        "\n".join(summary) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
