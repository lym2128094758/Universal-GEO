"""Run deterministic local research jobs with version-bound per-item checkpoints."""

import argparse
import json
from pathlib import Path
from statistics import median
from time import perf_counter

from geo.build_strategy import fingerprint
from geo.build_verify import verify
from geo.document_processing.studio_layout import structure
from geo.studio.article import analyze, parse_snapshot
from geo.studio.intelligence import diagnose

BENCH_LENGTHS = (300, 1000, 3000, 10000, 30000, 50000, 100000)
VERSION = "autonomous-local-runner-v1"


def store(path, value):
    temporary = path.with_suffix(".pending")
    temporary.write_text(
        json.dumps(value, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )
    temporary.replace(path)


def digest(value):
    return fingerprint(
        json.dumps(value, ensure_ascii=False, sort_keys=True, separators=(",", ":"))
    )


def run_items(items, root, identity, operation):
    """Reuse final successful results, and retry failed jobs on the next invocation."""
    root.mkdir(parents=True, exist_ok=True)
    ledger_path = root / "ledger.json"
    signature = digest({"version": VERSION, "identity": identity, "items": items})
    ledger = (
        json.loads(ledger_path.read_text(encoding="utf8"))
        if ledger_path.exists()
        else {"signature": signature, "jobs": {}}
    )
    if ledger["signature"] != signature:
        raise ValueError(
            "Existing result directory belongs to a different configuration or input"
        )
    for index, item in enumerate(items):
        key = f"{index:05}"
        existing = ledger["jobs"].get(key)
        if existing and existing["status"] == "COMPLETED":
            if existing["result_digest"] != digest(existing["result"]):
                raise ValueError("Checkpoint result digest mismatch")
            continue
        record = {
            "status": "RUNNING",
            "attempts": 1 + (existing or {}).get("attempts", 0),
        }
        ledger["jobs"][key] = record
        store(ledger_path, ledger)
        try:
            result = operation(item)
        except (ValueError, OSError, RuntimeError, KeyError) as error:
            record.update(status="FAILED", error_type=type(error).__name__)
        else:
            record.update(
                status="COMPLETED", result=result, result_digest=digest(result)
            )
        store(ledger_path, ledger)
    if len(ledger["jobs"]) != len(items):
        raise ValueError("Research coverage mismatch")
    return ledger


def test_source(chars):
    unit = "设备说明：控制器采用本地网络。设备仅在室内使用。开关与配置见操作指南。\n\n"
    return (
        "# 控制设备\n\n"
        + (unit * ((chars // len(unit)) + 1))[: chars - len("# 控制设备\n\n")]
    )


def percentile(values, fraction):
    if len(values) == 1:
        return values[0]
    index = fraction * (len(values) - 1)
    a = int(index)
    b = min(a + 1, len(values) - 1)
    return values[a] + (index - a) * (values[b] - values[a])


def performance(item):
    text = test_source(item["length"])
    times = {
        k: []
        for k in ("parse", "layout", "features", "diagnostics", "independent_wp13_noop")
    }
    source_hash = fingerprint(text)
    for _ in range(item["repetitions"]):
        start = perf_counter()
        ir = parse_snapshot(text)
        times["parse"].append((perf_counter() - start) * 1000)
        start = perf_counter()
        layout = structure(text, ir)
        times["layout"].append((perf_counter() - start) * 1000)
        start = perf_counter()
        analyzed = analyze(text, "控制器使用条件", "markdown", _ir=ir)
        times["features"].append((perf_counter() - start) * 1000)
        start = perf_counter()
        diagnosed = diagnose(text, ["控制器使用条件？"], extended=True)
        times["diagnostics"].append((perf_counter() - start) * 1000)
        start = perf_counter()
        result = verify(text, text, source_sha256=source_hash, patches=[])
        times["independent_wp13_noop"].append((perf_counter() - start) * 1000)
        if (
            layout["source_sha256"] != source_hash
            or analyzed["Document"]["hash"] != source_hash
            or diagnosed["source_sha256"] != source_hash
            or result["status"] != "PASS"
        ):
            raise ValueError("Source integrity or strict no-op gate changed")
    return {
        "length": len(text),
        "repetitions": item["repetitions"],
        "model_calls": 0,
        "code_stages": {
            name: {
                "median_ms": round(median(values), 3),
                "p95_ms": round(percentile(sorted(values), 0.95), 3),
            }
            for name, values in times.items()
        },
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("mode", choices=("inventory", "diagnose", "verify", "performance"))
    p.add_argument("--out", type=Path)
    p.add_argument("--input", type=Path)
    p.add_argument("--identity", default="local")
    p.add_argument("--repetitions", type=int, default=3)
    args = p.parse_args()
    if args.mode == "inventory":
        print(
            json.dumps(
                {
                    "runner": VERSION,
                    "modes": ["diagnose", "verify", "performance"],
                    "checkpoint": "per item",
                    "cloud_calls": 0,
                },
                indent=2,
            )
        )
        return
    if not args.out or not 1 <= args.repetitions <= 20:
        p.error("--out and a valid repetition count are required")
    if args.mode == "performance":
        rows = [{"length": n, "repetitions": args.repetitions} for n in BENCH_LENGTHS]
        action = performance
    else:
        if not args.input:
            p.error("--input is required")
        rows = json.loads(args.input.read_text(encoding="utf8"))
        if not isinstance(rows, list):
            p.error("input must be a list")

        def action(item):
            if args.mode == "diagnose":
                return diagnose(
                    item["source"],
                    item["queries"],
                    item.get("format", "markdown"),
                    extended=True,
                )
            return verify(
                item["source"],
                item["candidate"],
                queries=item.get("queries", []),
                source_sha256=fingerprint(item["source"]),
            )

    ledger = run_items(
        rows, args.out, {"mode": args.mode, "source_revision": args.identity}, action
    )
    total = len(ledger["jobs"])
    completed = sum(x["status"] == "COMPLETED" for x in ledger["jobs"].values())
    print(
        json.dumps(
            {
                "mode": args.mode,
                "total": total,
                "complete": completed,
                "failed": total - completed,
            }
        )
    )
    if total != completed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
