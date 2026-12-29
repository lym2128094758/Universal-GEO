"""Rebind immutable local answers and optionally fill a small historical CPU-only panel."""

import argparse
import json
import os
from collections import Counter, defaultdict
from pathlib import Path
from unittest.mock import patch

from geo.build_lab.mvp_engine import prompt
from geo.build_strategy import fingerprint
from geo.studio import models8
from scripts.bt2_environment import NATURAL, PROBE
from scripts.bt_infer import peers, search
from scripts.core002_generate import cached
from scripts.engine_v2_width import write
from scripts.fix001_panorama_review import chosen
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash, freeze
from scripts.rd4_matrix421 import grade
from scripts.rd4_models441 import serial
from scripts.rd4_score471 import score
from scripts.v4_environments import target

MODELS = ("qwen25_15b", "qwen3_8b")
ARMS = ("B0", "B1", "B8", "B9", "rawGEO")
METRICS = (
    "parsed",
    "correct",
    "adopted",
    "target",
    "supported",
    "abstain",
    "claim_unverified",
    "attribution_error",
    "quote_without_use",
    "promise",
)
MEMORY = {"qwen25_15b": 2400, "qwen3_8b": 6656}


def exact_key(version, message):
    return fingerprint(
        json.dumps([version, "answer", message, 165, 137, 0], ensure_ascii=False)
    )


def validate(r, req, message, version):
    values = (
        r["key"],
        r["prompt"],
        r["prompt_hash"],
        r["model_version"],
        r["kind"],
        r["seed"],
        r["temperature"],
        r["limit"],
        r["constrained"],
    )
    if values != (
        req,
        message,
        fingerprint(message),
        version,
        "answer",
        137,
        0,
        165,
        True,
    ):
        raise ValueError(
            "receipt did not match the context, model, and decoding configuration"
        )


def frozen_history(fix):
    p = next(fix.glob("17_*"))
    docs = read(p / "sealed/design.json")
    refs = read(p / "sealed/hidden-local.json")
    records = read(p / "protocol-v2-r1.json")["inputs"]
    assert all(file_hash(p / "sealed" / k) == h for k, h in records.items())
    for d in docs:
        family = d["id"]
        if family not in NATURAL:
            continue
        data = chosen(p, family)
        extra = [
            "candidate:" + r["id"]
            for r in data["preview"]["candidates"]
            if r["eligible"] and r["operation"] == "E06"
        ]
        assert len(extra) <= 1
        allowed = set(ARMS + tuple(extra))
        for r in read(p / "qwen25_15b" / (family + ".json")):
            if r["arm"] not in allowed:
                continue
            role = r["role"]
            ref = refs[family]["hidden"][role]
            snap = search(data["versions"][r["arm"]], peers(d, docs), ref)
            yield {
                "panel": "verified_fix001",
                "family": family,
                "role": f"hidden{role}",
                "arm": "SAFE_E06" if r["arm"] in extra else r["arm"],
                "setting": "GE-02",
                "snapshot": snap,
                "ref": ref,
                "historical_record": r,
            }


def find_receipt(sources, key):
    for label, root in sources:
        f = root / (key + ".json")
        if f.is_file():
            return label, read(f)
    return None, None


def build(folder, output, fix, v4, models, allow_cpu):
    output.mkdir(parents=True, exist_ok=True)
    prior = fix.parent / "GEO-AUTONOMOUS-RD-004"
    pins = read(prior / "protocols/RD4-P1/model_manifest.json")
    grid = folder / "answer-jobs-private.json"
    jobs = list(frozen_history(fix)) + read(grid)
    freeze(
        output,
        {
            "answer-plan.json": {
                "grid": file_hash(grid),
                "code": file_hash(Path(__file__)),
                "models": {k: pins[k] for k in MODELS},
                "generation_families": list(PROBE),
                "script_uses_labels_after_answer": True,
            }
        },
    )
    cache_locations = [
        ("fix001_natural", next(fix.glob("17_*")) / "cache"),
        ("v4_natural", next(v4.glob("22_*")) / "cache"),
        ("v4_grid", next(v4.glob("21_*")) / "run" / "cache"),
        ("fix10_grid", next(fix.glob("20_*")) / "cache"),
        ("bt11_cpu", output / "cache"),
    ]
    status = []
    rows = []
    request_keys = {}
    contexts = {}
    unique = defaultdict(dict)

    def run(model, client):
        if model not in models:
            return
        for job in jobs:
            if (output / "STOP").exists():
                return
            panel = job["panel"]
            if panel == "verified_fix001" and model != MODELS[0]:
                continue
            family, role, arm, mode = (
                job[k] for k in ("family", "role", "arm", "setting")
            )
            model_pin = pins[model]
            snap, ref = job["snapshot"], job["ref"]
            msg = prompt(ref["query"], snap)
            key = exact_key(model_pin, msg)
            n = request_keys.setdefault((model, key), len(request_keys) + 1)
            lab, r = find_receipt(cache_locations, key)
            error = ""
            if r is None:
                if panel != "new_crossed":
                    error = "prior_cache_missing"
                elif not allow_cpu:
                    error = "new_cpu_not_requested"
                elif (models8._memory()["available_mib"] or 0) < MEMORY[
                    model
                ] and model not in contexts:
                    error = "cpu_memory_below_threshold"
                else:

                    def cpu_client():
                        c, backend = client()
                        if backend["device_requested"] != "CPU":
                            raise ValueError("CPU device required")
                        contexts[model] = backend["device_requested"]
                        return c, backend

                    try:
                        r = cached(
                            output, cpu_client, model_pin, "answer", msg, 165, family
                        )
                        lab = "bt11_cpu"
                        print(model, family, role, arm, mode, "new", flush=True)
                    except (OSError, ValueError, RuntimeError) as exc:
                        error = type(exc).__name__
            if r is None:
                status.append(
                    {
                        "panel": panel,
                        "family": family,
                        "role": role,
                        "arm": arm,
                        "condition": mode,
                        "model": model,
                        "request": n,
                        "status": error,
                    }
                )
                continue
            validate(r, key, msg, model_pin)
            result = score(r["raw"], r["finish"], snap, ref)
            hist = job.get("historical_record")
            if hist is not None:
                assert key == hist["request"] and all(
                    result[k] == hist[k] for k in ("parsed", "correct", "adopted")
                )
            unique[model].setdefault(key, lab)
            assert unique[model][key] == lab
            observed = grade(target(snap), ref)
            classified = {k: int(result[k]) for k in METRICS}
            encounter = {
                "panel": panel,
                "family": family,
                "role": role,
                "arm": arm,
                "condition": mode,
                "model": model,
                "request": n,
                "receipt": lab,
                "input": r["usage"]["prompt_tokens"],
                "output": r["usage"]["completion_tokens"],
                "seconds": r["elapsed"],
                "hit": observed["hit"],
                "complete": observed["joint"],
                **classified,
            }
            rows.append(encounter)
            status.append(
                {
                    "panel": panel,
                    "family": family,
                    "role": role,
                    "arm": arm,
                    "condition": mode,
                    "model": model,
                    "request": n,
                    "status": "verified",
                }
            )
        print(model, len(unique[model]), Counter(unique[model].values()), flush=True)

    if allow_cpu:

        def wrapped(name, client):
            # Existing serial model runner owns the private loopback subprocess.
            # The patched device probe applies only inside this Python process.
            with patch.object(models8, "_device", return_value="CPU"):
                run(name, client)

        serial(prior, Path(os.environ["GEO_MVP_SMALL_MODEL"]), wrapped)
    else:
        for model in models:
            run(model, None)
    if not rows:
        raise ValueError("no verified results")
    counted = set()
    usage = {}
    for row in rows:
        key = (row["model"], row["request"])
        if key in counted:
            continue
        counted.add(key)
        tally = usage.setdefault((row["model"], row["receipt"]), Counter())
        tally["requests"] += 1
        tally["input"] += row["input"]
        tally["output"] += row["output"]
        tally["seconds"] += row["seconds"]
        tally["parsed"] += row["parsed"]
    write(output / "bt11-answers.csv", rows)
    write(output / "bt11-status.csv", status)
    write(
        output / "bt11-usage.csv",
        [{"model": k[0], "origin": k[1], **v} for k, v in sorted(usage.items())],
    )
    summary = {
        "positions": len(rows),
        "requested_positions": len(status),
        "dedup_requests": len(counted),
        "new_requests": sum(
            len([k for k, v in g.items() if v == "bt11_cpu"]) for g in unique.values()
        ),
        "blocked_positions": dict(
            Counter(x["status"] for x in status if x["status"] != "verified")
        ),
        "execution": contexts,
    }
    (output / "bt11-answer-summary.json").write_text(
        json.dumps(summary, indent=2) + "\n", encoding="utf8"
    )
    print(summary, flush=True)


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("grid", type=Path)
    p.add_argument("output", type=Path)
    p.add_argument("fix", type=Path)
    p.add_argument("v4", type=Path)
    p.add_argument("--cpu", action="store_true")
    p.add_argument("--model", action="append", choices=MODELS)
    args = p.parse_args()
    build(args.grid, args.output, args.fix, args.v4, args.model or MODELS, args.cpu)
