"""Closed dispatch table. Workers accept research payloads, never model credentials."""

import csv
import json
import os
from collections import Counter
from pathlib import Path
from statistics import fmean
from uuid import uuid4

from geo.build_planning import plan
from geo.build_strategy import preview
from geo.studio.article import analyze
from geo.studio.gateway import HOTFIX, history

ROOT = Path(os.environ.get("LOCALAPPDATA", Path.home())) / "UniversalGEO" / "Studio"
OUT = HOTFIX.parent / "GEO-SYSTEM-BUILD-001"
JOBS = (
    "article",
    "diagnosis",
    "optimize",
    "experiment",
    "metrics",
    "lifecycle",
    "dataset",
    "train",
    "report",
)
SAMPLE = """# 澄江图书馆 · 自习室预约指南

作者：公共服务研究组
发布时间：2026年12月12日

## 开放与预约

自习室面向持有有效读者证的读者开放。预约时，请在读者服务台出示本人证件并选择使用时段。工作人员核对当天的可用座位，登记后发放座位凭条。

## 时段与规则

| 区域 | 开放时段 | 单次时长 |
| --- | --- | --- |
| 安静区 | 上午 | 2小时 |
| 阅读区 | 下午 | 3小时 |

读者可根据阅读需求选择区域。临时离席时，请随身保管贵重物品，离开前将座位凭条交回服务台。

结论：自习室须凭读者证预约。"""
DEMO = {
    "name": "自习室预约指南",
    "text": SAMPLE,
    "format": "markdown",
    "query": "自习室如何预约",
    "frozen": [],
}


def seed(store):
    for name, body in (
        (
            "离线示例",
            {"client": "合成演示 · 公共服务", "description": "本地文章与历史回放"},
        ),
        ("研究草稿", {"client": "", "description": ""}),
    ):
        if not store.read("_", "project", name):
            store.save("_", "project", name, body)
    if not store.read("离线示例", "article"):
        store.save("离线示例", "article", DEMO["name"], DEMO)


def solve(data):
    text = data["text"]
    result = preview(text, data.get("query", ""), data.get("frozen", []))
    choices = [
        {
            "id": "OP_09A",
            "strategy": "STR_CORE_0009",
            "gain": 0,
            "cost": 1,
            "provides": ["anchor"],
        }
    ]
    if result["changed"]:
        choices.append(
            {
                "id": "OP_01A",
                "strategy": "STR_CORE_0001",
                "gain": 2,
                "cost": 1,
                "risk": 1,
                "requires": ["anchor"],
            }
        )
    problem = {"budget": data.get("budget", 3), "steps": 3, "actions": choices}
    report = plan(data.get("problem") or problem, data.get("algorithm", "GREEDY"))
    return {
        "result": report,
        "problem": data.get("problem") or problem,
        "reason": result["reason"],
        "evidence": "SYNTHETIC_TRANSITION",
    }


def generate(data):
    mode = data.get("mode", "A")
    if mode not in ("A", "B", "C"):
        raise ValueError("unknown mode")
    if mode != "A" or data.get("format", "markdown") not in ("markdown", "text"):
        return {
            "status": "BLOCKED",
            "text": data["text"],
            "changed": False,
            "reason": {
                "A": "仅支持可定位的纯文本与 Markdown",
                "B": "待授权 · 不连接外部生成",
                "C": "未配置已审批知识源",
            }[mode],
        }
    if data.get("algorithm"):
        decision = solve({**data, "problem": None})
        if "OP_01A" not in decision["result"]["operations"]:
            return {
                "status": "NO_OP",
                "changed": False,
                "reason": "未选取可执行操作",
                "text": data["text"],
            }
    return preview(data["text"], data.get("query", ""), data.get("frozen", []))


def csv_rows(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def overview():
    if not (HOTFIX / "model_usage.csv").exists():
        return {"available": False}
    rows = csv_rows(HOTFIX / "experiment_results.csv")

    def describe(data):
        vals = [
            float(i["delivered_independent_net"])
            for i in data
            if i["delivered_independent_net"]
        ]
        return {
            "n": len(data),
            "complete": sum(i["raw_complete"] == "True" for i in data),
            "edited": sum(i["retained_original"] == "False" for i in data),
            "ink": round(sum(float(i["ink_points"] or 0) for i in data), 3),
            "proxy": fmean(vals) if vals else None,
            "states": dict(Counter(i["status"] for i in data)),
        }

    groups = {
        f: {
            k: describe([r for r in rows if r[f] == k])
            for k in sorted({r[f] for r in rows})
        }
        for f in ("arm", "industry", "family")
    }

    def read(folder):
        path = OUT / folder / "summary.json"
        return (
            json.loads(path.read_text(encoding="utf-8-sig")) if path.exists() else None
        )

    return {
        "available": True,
        "ledger": history(),
        "groups": groups,
        "audit": read("01_历史审计"),
        "reward": read("06_收益"),
        "retrieval": csv_rows(HOTFIX / "13_检索评价/metrics.csv")
        if (HOTFIX / "13_检索评价/metrics.csv").exists()
        else [],
        "rows": rows,
        "replay": csv_rows(OUT / "01_历史审计/replay.csv")
        if (OUT / "01_历史审计/replay.csv").exists()
        else [],
        "paired": json.loads((HOTFIX / "17_统计分析/paired.json").read_bytes())
        if (HOTFIX / "17_统计分析/paired.json").exists()
        else None,
        "reward_rows": csv_rows(OUT / "06_收益/historical.csv")
        if (OUT / "06_收益/historical.csv").exists()
        else [],
    }


def dispatch(job, pulse):
    data = job["payload"]
    kind = job["kind"]
    if kind in ("article", "diagnosis"):
        return analyze(
            data["text"], data.get("query", ""), data.get("format", "markdown")
        )
    if kind == "optimize":
        return generate(data)
    if kind == "experiment":
        from geo.build_lab import run_experiment

        return run_experiment(
            data,
            ROOT / "runs" / str(job["id"]),
            progress=lambda i, n: pulse({"done": i, "total": n}),
        )
    if kind == "train":
        from geo.build_learning import demo

        return demo(seed=int(data.get("seed", 42)))
    if kind == "dataset":
        from geo.build_audit import candidates

        return [
            {
                "family": r["family"],
                "query": r["query"],
                "arm": r["arm"],
                "length": len(r["raw"]),
                "use": "DESCRIPTIVE_ONLY",
            }
            for r in candidates()
        ]
    if kind in ("metrics", "report"):
        report = overview()
        if not report["available"]:
            raise FileNotFoundError("missing archive")
        return json.loads(
            json.dumps(
                {k: report[k] for k in ("groups", "audit", "reward", "ledger")},
                default=str,
            )
        )
    raise ValueError("unsupported job")


def snapshot_store(store, space):
    """Export version history, then verify row-for-row in a separate scratch schema."""
    import hashlib
    import zipfile

    from sqlalchemy import text

    directory = ROOT / "backups"
    directory.mkdir(parents=True, exist_ok=True)
    path = directory / (uuid4().hex + ".zip")
    with store.engine.begin() as db:
        db.execute(text("SET TRANSACTION ISOLATION LEVEL REPEATABLE READ"))
        counts = {}
        with zipfile.ZipFile(path, "x", compression=zipfile.ZIP_DEFLATED) as z:
            for table, where in [
                ("records", "space=:s OR (space='_' AND name=:s)"),
                ("jobs", "space=:s"),
                ("events", "job IN (SELECT id FROM geo_studio.jobs WHERE space=:s)"),
            ]:
                query = f"SELECT * FROM geo_studio.{table} WHERE {where}"
                rows = (
                    db.execute(
                        text(f"SELECT row_to_json(t)::text FROM ({query}) t"),
                        {"s": space},
                    )
                    .scalars()
                    .all()
                )
                blob = ("[" + ",".join(rows) + "]").encode()
                counts[table] = len(rows)
                z.writestr(table + ".json", blob)
            for obj in (
                ROOT / "objects" / hashlib.sha256(space.encode()).hexdigest()
            ).glob("*"):
                if obj.is_file() and not obj.is_symlink():
                    z.write(obj, "objects/" + obj.name)
        with zipfile.ZipFile(path) as z:
            if z.testzip():
                raise ValueError("CRC")
            objects = [name for name in z.namelist() if name.startswith("objects/")]
            for obj in objects:
                if hashlib.sha256(z.read(obj)).hexdigest() != obj.split("/")[1]:
                    raise ValueError("object restore mismatch")
            for table, n in counts.items():
                db.exec_driver_sql(
                    f"CREATE TEMP TABLE check_{table} (LIKE geo_studio.{table} INCLUDING ALL) ON COMMIT DROP"
                )
                db.execute(
                    text(
                        f"INSERT INTO check_{table} SELECT * FROM jsonb_populate_recordset(NULL::geo_studio.{table},CAST(:b AS jsonb))"
                    ),
                    {"b": z.read(table + ".json").decode()},
                )
                if (
                    db.exec_driver_sql(f"SELECT count(*) FROM check_{table}").scalar()
                    != n
                    or db.exec_driver_sql(
                        f"SELECT * FROM check_{table} EXCEPT SELECT * FROM geo_studio.{table}"
                    ).first()
                ):
                    raise ValueError("restore mismatch")
    return {
        "file": str(path),
        "rows": counts,
        "restore": "TEMP_TABLE_MATCH",
        "objects_verified": len(objects),
        "sha256": hashlib.sha256(path.read_bytes()).hexdigest(),
    }
