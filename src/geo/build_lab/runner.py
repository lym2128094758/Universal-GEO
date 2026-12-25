"""Atomic, resumable offline experiment execution with frozen WP registration."""

import json
import os
from contextlib import nullcontext
from datetime import UTC, datetime
from pathlib import Path
from random import Random
from uuid import uuid4

from geo.experiments.assignment import assign
from geo.experiments.provenance import digest
from geo.experiments.registration import Protocol

from .contracts import Experiment, default_config
from .stages import index_for, observe
from .stats import aggregate, strata


def write(path, value):
    temp = path.with_name(uuid4().hex + ".tmp")
    temp.write_text(
        json.dumps(value, ensure_ascii=False, indent=2, allow_nan=False),
        encoding="utf-8",
    )
    os.replace(temp, path)


def allocation(p: Protocol):
    assignments = assign(
        p.experiment_id,
        p.families,
        p.arms,
        mode=p.allocation,
        seed=p.seed,
        assigned_at=p.window_start,
    )
    return [row.model_dump(mode="json") for row in assignments]


def freeze(c, out):
    reg = out / "registration.json"
    if reg.exists():
        data = json.loads(reg.read_bytes())
        previous = Protocol.model_validate(data["protocol"])
        current = c.preregister(previous.window_start)
        if previous != current or current.preregistration_hash != data["digest"]:
            raise ValueError("configuration or manifest has changed")
        if not isinstance(data.get("assignments"), list) or digest(
            data["assignments"]
        ) != digest(allocation(current)):
            raise ValueError("allocation has changed")
        return current
    p = c.preregister(datetime.now(UTC))
    write(
        reg,
        {
            "protocol": p.model_dump(mode="json"),
            "digest": p.preregistration_hash,
            "assignments": allocation(p),
        },
    )
    return p


def run_experiment(config: dict, output: Path, *, progress=None, max_tasks=None):
    """The output directory belongs to one frozen run. Never fetch user-supplied URLs."""
    if max_tasks is not None and (type(max_tasks) != int or max_tasks < 0):
        raise ValueError("invalid step count")
    if config.get("environment") in ("E4", "E5", "E6"):
        from .imported import imported_analysis

        if (Path(output) / "registration.json").exists() or max_tasks is not None:
            raise ValueError("use a separate directory for an atomic import")
        return imported_analysis(config, Path(output), progress)
    if (Path(output) / "import.json").exists():
        raise ValueError("import directory reserved")
    if config.get("dataset") == "demo" and "families" not in config:
        config = default_config() | config
    c = Experiment.model_validate(config)
    out = Path(output)
    out.mkdir(exist_ok=True, parents=True)
    protocol = freeze(c, out)
    stamp = protocol.preregistration_hash
    jobs = [(f, q, a) for f in c.selected for q in f.queries for a in c.arms]
    Random(c.seed).shuffle(jobs)
    cache = out / "units"
    cache.mkdir(exist_ok=True)
    rows = []
    pending = []
    for f, q, a in jobs:
        path = cache / (digest([stamp, f.id, q.id, a.id]) + ".json")
        if path.exists():
            item = json.loads(path.read_bytes())
            if item["checksum"] != digest([stamp, item["row"]]) or [
                item["row"][k] for k in ("family", "query_id", "arm")
            ] != [f.id, q.id, a.id]:
                raise ValueError("invalid checkpoint")
            rows.append(item["row"])
        else:
            pending.append((f, q, a, path))
    if progress:
        progress(len(rows), len(jobs))
    todo = pending[:max_tasks]
    errors = []
    current = None
    # User cancellation and lease exceptions raised by progress always propagate.
    try:
        with index_for(c) if todo else nullcontext() as index:
            for f, q, a, path in todo:
                current = [f.id, q.id, a.id]
                row = observe(c, f, q, a, index)
                write(path, {"row": row, "checksum": digest([stamp, row])})
                rows.append(row)
                if progress:
                    progress(len(rows), len(jobs))
    except Exception as exc:
        errors.append(
            {
                "unit": current,
                "error": type(exc).__name__,
                "time": datetime.now(UTC).isoformat(),
            }
        )
        write(out / f"failure-{uuid4().hex}.json", errors)
        raise
    complete = len(rows) == len(jobs)
    rows.sort(key=lambda r: (r["family"], r["query_id"], r["arm"]))
    result = {
        "status": "COMPLETED" if complete else "PAUSED",
        "done": len(rows),
        "total": len(jobs),
        "summary": {},
        "rows": rows,
        "protocol": stamp,
        "environment": c.environment,
        "dataset": c.dataset,
        "inference": "OFFLINE_ONLY",
    }
    if complete:
        opts = {"arms": list(protocol.arms), "seed": c.seed}
        if c.kind == "planner":
            opts["metric"] = "predicted_gain"
        result["summary"] = aggregate(rows, **opts)
        result["industry"] = strata(rows, "industry", **opts)
        result["intent"] = strata(rows, "intent", **opts)
        result["length"] = strata(rows, "length", **opts)
        if c.environment == "E3":
            result["rr"] = aggregate(rows, metric="target_rr", **opts)
        if c.environment == "E2":
            result["selection"] = aggregate(rows, metric="mock_selection", **opts)
            result["position"] = aggregate(rows, metric="position_bias", **opts)
    write(out / "results.json", result)
    report = [
        "# 本地实验",
        f"环境 {c.environment} · {result['status']} · {len(rows)}/{len(jobs)}",
        "",
        f"预注册 {stamp}",
        "",
        "同文章族先聚合查询，按文章族等权。缺失独立报告。检索仅代表本地环境，模拟选择器没有真实回答或平台收益。",
        "",
    ]
    if complete:
        report += [
            f"|臂|有效文章族|{result['summary']['metric']} 均值|缺失查询|",
            "|---|---:|---:|---:|",
        ]
        for name, metrics in result["summary"]["arms"].items():
            report.append(
                f"|{name}|{metrics['n']}|{metrics['mean']}|{metrics['missing']}|"
            )
    (out / "report.md").write_text("\n".join(report) + "\n", encoding="utf-8")
    return result
