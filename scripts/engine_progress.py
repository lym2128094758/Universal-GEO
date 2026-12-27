"""Offline checkpoint verifier for the three signed-off engineering rounds."""

import argparse
import hashlib
import json
import os
import re
import subprocess
from datetime import UTC, datetime
from pathlib import Path
from xml.etree import ElementTree

ROOT = Path(__file__).resolve().parents[1]
SPEC = ROOT / "docs/roadmap/GEO-ENGINE-V1.md"
NAMES = [
    "01_第一轮可用引擎",
    "02_第二轮专用模型训练",
    "03_第三轮实验与学习闭环",
    "FINAL_三轮联合验收",
]
STATUS = {"PENDING", "RUNNING", "PASSED", "FAILED", "BLOCKED", "NOT_APPLICABLE"}


def sha(f):
    return hashlib.sha256(f.read_bytes()).hexdigest()


def read(f):
    return json.loads(f.read_text(encoding="utf8"))


def write(f, v):
    f.parent.mkdir(parents=True, exist_ok=True)
    tmp = f.with_suffix(".pending")
    tmp.write_text(
        v if isinstance(v, str) else json.dumps(v, ensure_ascii=False, indent=2) + "\n",
        encoding="utf8",
    )
    os.replace(tmp, f)


def current():
    return subprocess.check_output(
        ["git", "rev-parse", "HEAD"], cwd=ROOT, text=True
    ).strip()


def counts(xml):
    rows = list(ElementTree.parse(xml).iter("testcase"))
    ids = {(r.get("classname"), r.get("name")) for r in rows}
    if not rows or len(rows) != len(ids):
        raise ValueError("empty or duplicate tests")
    fail, skip, errors = [
        sum(r.find(name) is not None for r in rows)
        for name in ("failure", "skipped", "error")
    ]
    return {
        "passed": len(rows) - fail - skip - errors,
        "failed": fail,
        "skipped": skip,
        "errors": errors,
    }


def audit(root):
    data = read(root / "GEO_ENGINE_TASK_QUEUE.json")
    if data["plan"] != sha(SPEC) or data["plan"] != sha(root / SPEC.name):
        raise ValueError("input drift")
    for row in data["steps"]:
        if row["state"] not in STATUS:
            raise ValueError("unknown state")
        if row["state"] in {"BLOCKED", "FAILED", "NOT_APPLICABLE"} and not row.get(
            "reason"
        ):
            raise ValueError("missing reason")
        if row["state"] != "PASSED":
            continue
        if (
            not row.get("artifacts")
            or not row.get("command")
            or not row.get("passed")
            or row.get("failed") != 0
        ):
            raise ValueError("unsubstantiated pass")
        for a in row["artifacts"]:
            f = (root / a["path"]).resolve()
            if (
                not f.is_relative_to(root.resolve())
                or not f.is_file()
                or not f.read_bytes().strip()
                or sha(f) != a["sha256"]
            ):
                raise ValueError("evidence drift")
        if row["inputs"] != data["plan"]:
            raise ValueError("wrong plan")
    for name in NAMES:
        a = read(root / name / "acceptance.json")
        if a["state"] == "PASSED" or a.get("checks", {}).get("engineering") == "PASSED":
            if (
                a["input_manifest"] != data["plan"]
                or not a.get("source_revision")
                or a["source_revision"] != a.get("tested_revision")
            ):
                raise ValueError("stale run")
            report = root / name / "full.xml"
            if (
                counts(report) != a["tests"]
                or a["tests"]["failed"]
                or a["tests"]["errors"]
                or a["tests"]["passed"] < 1505
                or sha(report) != a.get("junit_sha256")
            ):
                raise ValueError("wrong suite")
            if not a["steps"] or (
                a["state"] == "PASSED"
                and any(
                    z["state"] not in {"PASSED", "NOT_APPLICABLE"} for z in a["steps"]
                )
            ):
                raise ValueError("incomplete stage")
            for item in a.get("artifacts", []):
                f = (root / name / item["path"]).resolve()
                if (
                    not f.is_relative_to((root / name).resolve())
                    or not f.read_bytes().strip()
                    or sha(f) != item["sha256"]
                ):
                    raise ValueError("stage artifact drift")
            if a["round"] != "FINAL":
                snapshot = read(root / name / "snapshot.json")
                if snapshot["revision"] != a["source_revision"] or snapshot[
                    "archive_sha256"
                ] != sha(root / name / ("source-" + snapshot["revision"][:9] + ".zip")):
                    raise ValueError("snapshot drift")
            for k, h in a.get("bindings", {}).items():
                if sha(root / k) != h:
                    raise ValueError("model or data mismatch")
    return {s: sum(x["state"] == s for x in data["steps"]) for s in sorted(STATUS)}


def init(root):
    queue = root / "GEO_ENGINE_TASK_QUEUE.json"
    if queue.exists():
        return audit(root)
    s = SPEC.read_text(encoding="utf8")
    digest = sha(SPEC)
    if sha(root / SPEC.name) != digest:
        raise ValueError("source mismatch")
    steps = []
    for match in re.finditer(r"(?ms)^## (\d\d\.\d) ([^\n]+)\n(.*?)(?=^#|\Z)", s):
        key, title, body = match.groups()
        for i, item in enumerate(
            re.split(r"(?:\n\n|\n- )", body.strip().removeprefix("- ")), 1
        ):
            if item.strip():
                steps.append(
                    {
                        "id": f"{key}.{i:02}",
                        "title": title,
                        "requirement": item,
                        "state": "PENDING",
                        "inputs": digest,
                        "artifacts": [],
                        "passed": None,
                        "failed": None,
                        "command": None,
                        "source_revision": None,
                        "reason": None,
                    }
                )
    if {x["id"][:4] for x in steps} != {
        f"{i:02}.{j}" for i, n in enumerate((3, 4, 4), 1) for j in range(1, n + 1)
    }:
        raise ValueError("missing section")
    write(
        queue,
        {
            "plan": digest,
            "input_revision": current(),
            "instructions": s.split("# 第一轮")[0],
            "steps": steps,
            "next": steps[0]["id"],
        },
    )
    for i, name in enumerate(NAMES, 1):
        stage = {
            "round": f"GEO-ENGINE-{i:02}" if i < 4 else "FINAL",
            "state": "PENDING",
            "source_revision": None,
            "input_manifest": digest,
            "steps": [z for z in steps if z["id"].startswith(f"{i:02}.")],
            "tests": dict.fromkeys(["passed", "failed", "skipped", "errors"]),
            "checks": dict.fromkeys(
                ["engineering", "safety", "offline_effect", "human", "live"], "NOT_RUN"
            ),
            "artifacts": [],
            "blockers": [],
            "next_command": None,
            "sync": {"state": "PENDING", "public_sha": None},
        }
        for k in ("acceptance", "progress"):
            write(root / name / (k + ".json"), stage)
    return audit(root)


def refresh(root):
    states = audit(root)
    q = read(root / "GEO_ENGINE_TASK_QUEUE.json")
    a = [read(root / k / "acceptance.json") for k in NAMES]
    stamp = datetime.now(UTC).isoformat()
    write(
        root / "GEO_ENGINE_ACCEPTANCE.json",
        {"checked": stamp, "plan": q["plan"], "steps": states, "rounds": a},
    )
    write(
        root / "GEO_ENGINE_MASTER_PROGRESS.md",
        "# 三轮引擎研发进度\n\n"
        + stamp
        + "\n\n[完整任务书](GEO-ENGINE-V1.md) · [逐项记录](GEO_ENGINE_TASK_QUEUE.json) · [恢复](GEO_ENGINE_RESUME.md)\n\n"
        + "\n".join(
            f"- [{n}]({n}/acceptance.json)　{z['state']}"
            for n, z in zip(NAMES, a, strict=True)
        )
        + "\n\n下一项 "
        + str(q["next"])
        + "\n\n"
        + "\n".join(
            f"- {x['id']} {x['title']}　{x['state']}　{x.get('reason') or ''}"
            for x in q["steps"]
        )
        + "\n",
    )
    return states


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("mode", choices=("init", "check", "refresh"))
    p.add_argument("root", type=Path)
    a = p.parse_args()
    print({"init": init, "check": audit, "refresh": refresh}[a.mode](a.root))
