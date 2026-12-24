"""Immutable Pilot-002/003 evidence readers. No dispatch, DB or HTTP clients."""

import csv
import json
from hashlib import sha256
from pathlib import Path

DEFAULT = Path("D:/gpt/outputs/GEO-MODEL-002-R2-HOTFIX")


def read(path):
    return json.loads(path.read_bytes())


def rows(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def digest(body):
    return sha256(body.encode() if isinstance(body, str) else body).hexdigest()


def child(root, *segments):
    path = root.joinpath(*segments).resolve()
    if not path.is_relative_to(root.resolve()):
        raise ValueError("Outside evidence root")
    return path


def sources(hotfix=DEFAULT):
    hotfix = Path(hotfix)
    return {
        "002": hotfix.parent / "GEO-MODEL-002-R1/10_真实模型请求与响应",
        "003": hotfix / "09_五组真实实验/live",
        "joint": hotfix / "15_联合查询优化实验/live",
        "special": hotfix / "07_18条策略执行矩阵/special",
        "review": hotfix / "06_必要证据与金标审查/independent",
        "provider-recheck": hotfix / "19_自动化测试/provider-recheck",
        "full-budget-probe": hotfix / "19_自动化测试/full-budget-probe",
    }


def cell(root, family, query):
    base = child(root, family, query)
    result = base / "result.json"
    return read(result if result.exists() else base / "result.provider-429.json")


def cases(hotfix=DEFAULT):
    """Yield the archived case, its selected arm and the original experiment row."""
    root = sources(hotfix)["002"]
    for row in rows(Path(hotfix) / "experiment_results.csv"):
        if row["pilot"] != "002" or row["arm"] not in ("B", "C", "D", "E"):
            continue
        family, query = row["family"], row["query"]
        spec = read(
            child(
                Path(hotfix),
                "02_Pilot002真实模型运行结果/冻结输入",
                family,
                "case.json",
            )
        )
        record = cell(root, family, query)
        if spec["source"] != record["arms"]["A"]["retained"]:
            raise ValueError("Frozen article and control disagree")
        yield row, spec, record


def public(row, spec, record):
    arm = record["arms"][row["arm"]]
    return {k: row[k] for k in ("family", "query", "arm", "status", "reason")} | {
        "question": record["query"],
        "original": spec["source"],
        "raw": arm.get("raw"),
        "retained": arm["retained"],
        "frozen": spec["frozen"],
        "facts": spec["facts"],
    }


def candidates(hotfix: Path = DEFAULT):
    """Read complete B/C/D drafts only. E reuses D and is not another sample."""
    for row, spec, record in cases(hotfix):
        if row["arm"] != "E" and row["raw_complete"] == "True":
            yield public(row, spec, record)


def replay_response(source, raw_responses, receipt):
    """Verify each visible JSON edit, then reconstruct the approved byte edits."""
    raw = source.encode()
    if digest(raw) != receipt["source_sha256"] or receipt["is_mock"]:
        raise ValueError("Source hash or provenance mismatch")
    patches = receipt["patches"]
    if not patches or len(raw_responses) != len(patches):
        raise ValueError("Missing model outputs")
    changes = []
    for patch, response in zip(patches, raw_responses, strict=True):
        body = json.loads(response)
        (edit,) = body["edits"]
        if (
            body["plan_id"] != patch["plan_id"]
            or edit["block_id"] != patch["block_id"]
            or edit["action"] != patch["action"]
            or edit["new_text"].strip() != patch["after"].strip()
            or set(body["cited_fact_ids"]) != set(patch["cited_fact_ids"])
            or digest(patch["after"]) != patch["replacement_sha256"]
        ):
            raise ValueError("Model response does not match the patch")
        start, end = patch["original_byte_start"], patch["original_byte_end"]
        if (
            not 0 <= start < end <= len(raw)
            or digest(raw[start:end]) != patch["original_content_sha256"]
        ):
            raise ValueError("Patch target mismatch")
        if patch["action"] == "insert_after":
            start = end
        elif patch["action"] != "replace" or raw[start:end] != patch["before"].encode():
            raise ValueError("Unexpected edit")
        changes.append((start, end, patch["after"].encode()))
    right = len(raw)
    for start, end, after in sorted(changes, reverse=True):
        if end > right:
            raise ValueError("Overlapping edits")
        raw = raw[:start] + after + raw[end:]
        right = start
    if digest(raw) != receipt["generated_sha256"]:
        raise ValueError("Generated hash mismatch")
    return raw.decode()
