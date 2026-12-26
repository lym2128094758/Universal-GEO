"""Recompute the 62-operation executor and workbench evidence matrix."""

import argparse
import csv
import inspect
import json
from collections import Counter
from pathlib import Path

from geo.build_strategy import engine
from geo.studio import flow
from scripts.ops2_acceptance import OPS, business, check

ROOT = Path(__file__).resolve().parents[1]
_SOURCE = ROOT / "research" / "results" / "operations-build094.csv"


def location(function):
    path = Path(inspect.getsourcefile(function)).resolve().relative_to(ROOT)
    return f"{path.as_posix()}:{inspect.getsourcelines(function)[1]}"


def audit():
    with _SOURCE.open(encoding="utf-8-sig", newline="") as stream:
        traced = {row["操作"]: row for row in csv.DictReader(stream)}
    if set(OPS) != set(traced) or len(OPS) != 62:
        raise ValueError("registered operations and traced evidence differ")
    connected = {"OP_" + code for code in flow.ALLOWED}
    rows = []
    for key, op in OPS.items():
        measured = check(key)
        normal = measured["cases"][0]["output"]
        old = measured["cases"][0]["input"]["text"]
        changes = normal.get("details", {}).get("edits", [])
        latest = business(measured)
        route = op["route"]
        if route == "MOVE":
            implementation = engine._move
        elif route in engine.EDIT:
            implementation = engine._replacement
        else:
            implementation = engine._read
        prior = traced[key]
        failures = [
            f"{case['scenario']}={case['output']['reason']}"
            for case in measured["cases"]
            if case["output"]["status"] == "BLOCKED"
        ]
        dispatch = "正文" if key in connected else "独立路由或离线夹具"
        witness = prior["实际接线证据"]
        if key == "OP_05A":
            witness = "BUILD-095 隔离 PostgreSQL，人工指定的完整定义原句审核并保存 v2"
        elif key == "OP_08B":
            witness = "BUILD-095 隔离 PostgreSQL，完整来源引文逐字对齐正文并保存 v2"
        blocker = (
            "通过工作台的触发范围以实测和授权为准"
            if key in connected
            else "正式正文模式尚缺受约束模型或业务接线"
            if route == "CONSTRAINED"
            else "正文召回或授权前置尚缺实库验收"
            if route in engine.EDIT
            else "依冻结职责执行，保留独立核验或人工边界"
        )
        action = (
            "优先复验实际工作台典型、反例、回退及收益"
            if key in connected
            else "对可接线的操作补齐来源与单步核验实证"
            if route in engine.EDIT
            else "在对应诊断、人工、技术或回退流程追踪结果"
        )
        rows.append(
            {
                "操作ID": key,
                "策略": op["parent_strategy_id"],
                "业务目的": op["name"],
                "冻结路由": route,
                "执行入口": location(engine.execute),
                "执行函数": implementation.__name__ + " · " + location(implementation),
                "必要输入": json.dumps(op["input_contract"], ensure_ascii=False),
                "触发条件": op["trigger_predicate_expr"],
                "前置依赖": ",".join(op["predecessors"]),
                "互斥关系": ",".join(op["conflicts"]),
                "原文定位": op["locate_method"],
                "授权证据": op["required_fact_source"],
                "独立核验": measured["audit"]["independent"]
                if measured["audit"]
                else "无需正文核验",
                "工作台接入": dispatch,
                "本次通用夹具召回": bool(latest["recalled"]),
                "本次通用夹具工作台核验": latest.get("verdict", ""),
                "实际入库证据索引": witness,
                "当前执行器例": normal["status"],
                "合成修改示例": json.dumps(
                    [{"原片段": old[a:b], "候选": text} for a, b, text in changes],
                    ensure_ascii=False,
                ),
                "失败案例": "；".join(failures),
                "当前限制": blocker,
                "后续研发": action,
            }
        )
    summary = {
        "strategies": len({r["策略"] for r in rows}),
        "operations": len(rows),
        "body_routes": len(connected),
        "frozen_routes": dict(Counter(r["冻结路由"] for r in rows)),
        "direct_fixture_candidates_including_simulated_responses": sum(
            r["当前执行器例"] == "CANDIDATE" for r in rows
        ),
        "generic_fixture_recalled": sum(r["本次通用夹具召回"] for r in rows),
        "generic_fixture_passed": sum(
            r["本次通用夹具工作台核验"] == "PASS" for r in rows
        ),
        "independent_executor_fixture_passed": sum(
            r["独立核验"] == "PASS" for r in rows
        ),
        "synthetic_controls": sum(
            r["失败案例"].count("；") + 1 for r in rows if r["失败案例"]
        ),
    }
    return rows, summary


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("directory", type=Path)
    args = parser.parse_args()
    rows, summary = audit()
    args.directory.mkdir(exist_ok=True, parents=True)
    with (args.directory / "operations-build095.csv").open(
        "w", encoding="utf-8-sig", newline=""
    ) as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(rows)
    (args.directory / "operation-audit-build095.json").write_text(
        json.dumps(summary, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    main()
