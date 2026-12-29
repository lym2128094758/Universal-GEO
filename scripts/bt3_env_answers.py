"""Local-only paired answering. Checks quote alignment, never supplies or guesses gold."""

import argparse
import os
from pathlib import Path

import httpx

from geo.build_lab.mvp_engine import prompt
from geo.studio.rd4_workbench import strict
from scripts.bt2_environment_answers import exact_key, validate
from scripts.core002_generate import cached
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read, store
from scripts.rd3_runner import file_hash, freeze
from scripts.rd4_models441 import serial


def quote_checks(record, snap):
    answer = quote = source = ""
    try:
        parsed = strict(record["raw"])
        valid = (
            record["finish"] == "stop"
            and isinstance(parsed, dict)
            and set(parsed) == {"answer", "source", "quote"}
            and all(isinstance(s, str) for s in parsed.values())
        )
        if valid:
            answer, quote, source = [
                parsed[k].strip() for k in ("answer", "quote", "source")
            ]
    except (ValueError, TypeError, RecursionError):
        valid = False
    literal = bool(quote and source in snap["parts"] and quote in snap["parts"][source])
    on_target = literal and snap["roles"][source].startswith("T")
    return {
        "parsed": int(valid),
        "abstain": int(valid and not (answer or quote or source)),
        "literal": int(literal),
        "target_quote": int(on_target),
        "answer_in_target_quote": int(bool(on_target and answer and answer in quote)),
        "wrong_reference": int(bool(source and not literal)),
    }


def requests(name, jobs):
    for job in jobs:
        bm25 = job["engine"] == "GE-02"
        if not bm25 and name == "qwen3_8b":
            continue
        message = prompt(job["query"], job["snapshot"])
        yield job, "normal", message
        if bm25 and name == "qwen25_15b":
            yield job, "full", "引用必须包含完整句并保留所有原有限定条件。\n" + message


def execute(root, out, weights):
    prior = root.parent / "GEO-AUTONOMOUS-RD-004"
    pins = read(prior / "protocols/RD4-P1/model_manifest.json")
    jobs = read(out / "jobs-local.json")
    allowed = ("qwen3_8b", "qwen25_15b")
    freeze(
        out,
        {
            "answer-plan.json": {
                "models": {n: pins[n] for n in allowed},
                "jobs": file_hash(out / "jobs-local.json"),
                "code": file_hash(Path(__file__)),
            }
        },
    )
    rows = []
    checks = {}
    status = []
    ids = {}
    previous = (
        read(out / "answer-lock.json") if (out / "answer-lock.json").exists() else {}
    )
    devices = previous.get("devices", {}).copy()
    for key, checksum in previous.get("receipts", {}).items():
        if file_hash(out / "cache" / (key + ".json")) != checksum:
            raise ValueError("changed local answer receipt")

    def study(name, client):
        if name not in allowed:
            return

        started = False

        def backend():
            nonlocal started
            result = client()
            started = True
            devices[name] = result[1]["device_requested"]
            return result

        unavailable = None
        for job, style, message in requests(name, jobs):
            stamp = {k: job[k] for k in ("family", "role", "arm", "engine")} | {
                "model": name,
                "prompt_kind": style,
            }
            key = exact_key(pins[name], message)
            path = out / "cache" / (key + ".json")
            slot = ids.setdefault(key, len(ids) + 1)
            if not path.exists() and unavailable:
                status.append(stamp | {"request": slot, "status": unavailable})
                continue
            try:
                r = cached(
                    out, backend, pins[name], "answer", message, 165, job["family"]
                )
            except (
                ValueError,
                RuntimeError,
                OSError,
                httpx.HTTPError,
                TimeoutError,
            ) as exc:
                if isinstance(exc, ValueError) and str(exc) in {
                    "artifact drift",
                    "cache mismatch",
                    "Wrong model",
                }:
                    raise
                error = type(exc).__name__
                if not started:
                    unavailable = error
                status.append(stamp | {"request": slot, "status": error})
                with (out / "errors-local.log").open("a", encoding="utf8") as f:
                    f.write(f"{name} {slot} {error} {str(exc)[:120]}\n")
                continue
            validate(r, key, message, pins[name])
            checks[key] = file_hash(path)
            rows.append(stamp | {"request": slot, **quote_checks(r, job["snapshot"])})
            status.append(stamp | {"request": slot, "status": "verified"})
            print(
                name,
                job["family"],
                job["arm"],
                style,
                slot,
                "reused" if r["hit"] else "new",
                flush=True,
            )

    serial(prior, weights, study)
    write(out / "env-status.csv", status)
    if rows:
        write(out / "env-answers.csv", rows)
    store(out / "answer-lock.json", {"receipts": checks, "devices": devices})
    print(
        len(rows),
        "verified of",
        len(status),
        "positions",
        len(checks),
        "unique",
        devices,
        flush=True,
    )


if __name__ == "__main__":
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root", type=Path)
    ap.add_argument("--run", default="v1")
    args = ap.parse_args()
    execute(
        args.root,
        next(args.root.glob("15_*")) / args.run,
        Path(os.environ["GEO_MVP_SMALL_MODEL"]),
    )
