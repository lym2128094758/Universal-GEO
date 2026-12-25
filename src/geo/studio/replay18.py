"""Strict, local-only recovery of archived candidates. Not a generation adapter."""

import csv
import io
from collections import Counter, defaultdict
from pathlib import Path

from geo.build_audit import DEFAULT, cases, digest, replay_response
from geo.build_audit.ledger import reconcile
from geo.studio.service import OUT

# Public checksum of the original BUILD-001 delivery manifest, not an editable sidecar.
PIN = "645b8ce5228d5e244b16192394d75fe2d117428ee88ec0b0c675186f72a06f88"  # pragma: allowlist secret - public file SHA256
IDENTITY = ("family", "query", "arm")
PUBLIC = ("trace", "family", "query", "arm", "recheck", "operations", "estimated_ink")
DETAILS = (
    "call_id",
    "operation",
    "template",
    "model",
    "returned",
    "request_sha256",
    "response_sha256",
    "finish_reason",
)


def require(ok):
    if not ok:
        raise ValueError("历史证据与原始指纹不一致，已停止回放")


def pinned(root: Path, pin=PIN):
    manifest = (root / "SHA256SUMS.txt").read_bytes()
    require(digest(manifest) == pin)
    mapping = {}
    for line in manifest.decode("utf-8-sig").splitlines():
        hashed, name = line.split("  ", 1)
        require(name not in mapping)
        mapping[name] = hashed
    result = []
    for file in ("replay.csv", "calls.csv"):
        name = "01_历史审计/" + file
        raw = (root / name).read_bytes()
        require(digest(raw) == mapping.get(name))
        result.append(
            list(csv.DictReader(io.StringIO(raw.decode("utf-8-sig"), newline="")))
        )
    return tuple(result)


def reconcile_calls(frozen, live):
    expected = {r["call_id"]: r for r in frozen}
    require(len(expected) == len(frozen) == len(live) > 0)
    for row in live:
        ref = expected.pop(row["call_id"], None)
        require(
            ref
            and all(
                k in row and ("" if row[k] is None else str(row[k])) == v
                for k, v in ref.items()
            )
        )
    require(not expected)


def rebuild(index, entries, visible, archive, trace=None, *, include_text=False):
    require(bool(trace) or not include_text)
    expected = {r["trace"]: r for r in index}
    require(len(expected) == len(index) > 0)
    if trace is not None:
        require(trace in expected)
        expected = {trace: expected[trace]}
    calls = defaultdict(list)
    for entry in entries:
        if entry["trace"] in expected:
            calls[entry["trace"]].append(entry)
    out = []
    for row, spec, record in archive:
        if row["arm"] not in ("B", "C", "D") or row["raw_complete"] != "True":
            continue
        arm = record["arms"][row["arm"]]
        receipt = arm.get("execution", {}).get("receipt")
        tid = receipt["trace_id"] if receipt else arm["trace_id"]
        if trace is not None and trace != tid:
            continue
        ref = expected.pop(tid, None)
        require(ref and ref.get("byte_match") == "True")
        source = spec["source"]
        events = calls[tid]
        texts = visible.get(tid, [])
        require(
            len(events) == len(texts) > 0 and digest(source) == ref["source_sha256"]
        )
        for event, output in zip(events, texts, strict=True):
            require(all(event[k] == row[k] == ref[k] for k in IDENTITY))
            require(
                event["pilot"] == "002"
                and event["source_sha256"] == ref["source_sha256"]
            )
            require(
                all(
                    event[k]
                    for k in ("model", "template", "request_sha256", "response_sha256")
                )
            )
            require(isinstance(output, str) and bool(output.strip()))
        if receipt:
            draft = replay_response(source, texts, receipt)
        else:
            require(len(texts) == 1)
            draft = texts[0]
        require(draft == arm["raw"] and digest(draft) == ref["reconstructed_sha256"])
        item = {k: ref[k] for k in (*PUBLIC, "source_sha256", "reconstructed_sha256")}
        item.update(
            kind="PATCHES" if receipt else "DIRECT",
            requests=len(events),
            byte_match=True,
            publication=False,
            reuse_for_new_article=False,
        )
        if include_text:
            item["responses"] = [
                {**{k: e[k] for k in DETAILS}, "output": text}
                for e, text in zip(events, texts, strict=True)
            ]
        out.append(item)
    require(not expected)
    return out


def inspect_history(trace=None, *, include_text=False):
    if trace is not None and (not isinstance(trace, str) or not trace):
        raise ValueError("缺少回放标识")
    try:
        index, frozen = pinned(OUT)
        if trace is not None:
            require(any(r["trace"] == trace for r in index))
        live, visible = reconcile(DEFAULT)
        reconcile_calls(frozen, live)
        verified = rebuild(
            index, live, visible, cases(DEFAULT), trace, include_text=include_text
        )
    except (
        OSError,
        KeyError,
        IndexError,
        TypeError,
        ValueError,
        AttributeError,
    ) as exc:
        raise ValueError("原始输入、请求、回执或候选无法完整核对，已拒绝回放") from exc
    return {
        "source": "HISTORICAL_REPLAY",
        "visible_only": True,
        "ledger_rows": len(live),
        "requests": sum(x["requests"] for x in verified),
        "candidates": len(verified),
        "method": dict(Counter(x["kind"] for x in verified)),
        "status": "MATCH",
        "external_calls": 0,
        "settlements": 0,
        "records": verified,
    }


if __name__ == "__main__":
    import json
    import sys

    result = inspect_history()
    with Path(sys.argv[1]).open("x", encoding="utf8") as stream:
        json.dump(result, stream, ensure_ascii=False, indent=2)
    print({k: v for k, v in result.items() if k != "records"})
