"""Blinded-to-selection local historical probes. No external model calls."""

import json
import os
import sys
from pathlib import Path

from geo.build_lab.mvp_engine import prompt
from scripts.bt_infer import peers, search
from scripts.core002_generate import cached
from scripts.engine_v2_width import write
from scripts.fix001_mechanism import PANEL
from scripts.rd2_audit225 import fingerprint, read
from scripts.rd3_runner import file_hash, freeze
from scripts.rd4_matrix421 import grade
from scripts.rd4_models441 import serial
from scripts.rd4_score471 import score
from scripts.v4_dense_panel import inputs
from scripts.v4_environments import chunks, context, grid, target


def reversed_context(snap):
    names = sorted(snap["parts"], key=int)
    return snap | {
        key: {k: snap[key][j] for k, j in zip(names, reversed(names), strict=True)}
        for key in ("parts", "roles")
    }


def schedule(root, source):
    docs, tasks = inputs(root)
    lock = read(source / "design-lock.json")
    if (
        file_hash(source / "design-local.json") != lock["panel"]
        or file_hash(root / "selection-lock.json") != lock["choices"]
    ):
        raise ValueError("wrong study")
    panel = read(source / "design-local.json")
    pins = read(source / "dense-lock.json")
    for d, n, ref, versions in tasks:
        k = d["id"]
        original = {
            "original": versions["A0"],
            "fixed": read(root / "chosen" / (k + ".json"))["versions"]["rawE06"],
            "A3": versions["A3"],
        }
        for name, t in original.items():
            yield "scale36", k, name, "GE-02", search(t, peers(d, docs), ref), ref
        if n != 1:
            continue
        f = source / "dense" / (k + ".json")
        if file_hash(f) != pins[k]:
            raise ValueError("dense drift")
        dense = read(f)["ranks"]["0"]
        for arm in PANEL:
            t = panel[k]["variants"][arm]
            snap = search(t, peers(d, docs), ref)
            yield "mechanism6", k, arm, "GE-02", snap, ref
            if arm in ("original", "fixed"):
                yield (
                    "mechanism6",
                    k,
                    arm,
                    "reversed_packed",
                    reversed_context(snap),
                    ref,
                )
            if arm in ("original", "fixed", "A3"):
                for e in ("GE-03", "GE-04", "GE-06"):
                    setting = grid()[e]
                    snap = context(
                        setting,
                        ref["query"],
                        chunks(t, setting) | peers(d, docs),
                        dense[arm],
                    )
                    yield "mechanism6", k, arm, e, snap, ref


def run(root, source, out, verify):
    pins = read(root / "software.json")["models"]
    jobs = list(schedule(root, source))
    if len(jobs) != 36 * 3 + 6 * (len(PANEL) + 2 + 3 * 3):
        raise ValueError("incomplete jobs")
    freeze(
        out,
        {
            "generation-lock.json": {
                "roles": "first per topic all 14 controls, order and engine probes, primary question only. 36 paired scale rows per control are prior R1 observations.",
                "pins": pins,
                "code": file_hash(Path(__file__)),
                "base": file_hash(source / "design-lock.json"),
                "dense": file_hash(source / "dense-lock.json"),
                "jobs": fingerprint(
                    json.dumps(jobs, ensure_ascii=False, sort_keys=True)
                ),
            }
        },
    )

    def execute(name, client):
        rows = []
        receipts = {}
        for panel, k, arm, mode, snap, ref in jobs:
            if (out / "STOP").exists():
                return
            msg = prompt(ref["query"], snap)
            key = fingerprint(
                json.dumps([pins[name], "answer", msg, 165, 137, 0], ensure_ascii=False)
            )
            sources = [
                root / "cache",
                root.parents[1]
                / "GEO-ENGINE-V4"
                / "21_六种模拟搜索引擎"
                / "run"
                / "cache",
                out / "cache",
            ]
            path = next((q for q in sources if (q / (key + ".json")).is_file()), None)
            if path is None:
                if verify or panel == "scale36":
                    raise ValueError("missing required cache " + k + " " + arm)
                r = cached(out, client, pins[name], "answer", msg, 165, k)
                path = sources[-1]
            else:
                r = read(path / (key + ".json"))
            if (
                r["key"],
                r["prompt"],
                r["prompt_hash"],
                r["model_version"],
                r["seed"],
                r["temperature"],
                r["limit"],
                r["constrained"],
            ) != (key, msg, fingerprint(msg), pins[name], 137, 0, 165, True):
                raise ValueError("unbound receipt")
            val = score(r["raw"], r["finish"], snap, ref)
            if panel == "scale36":
                old = next(
                    z
                    for z in read(root / name / (k + ".json"))
                    if z["role"] == 0
                    and z["arm"]
                    == {"fixed": "rawE06", "original": "A0", "A3": "A3"}[arm]
                )
                if old["request"] != key or any(
                    old[x] != val[x] for x in ("adopted", "correct", "parsed")
                ):
                    raise ValueError("old score mismatch")
            fresh = key not in receipts
            receipts.setdefault(key, 1 + len(receipts))
            rows.append(
                {
                    "panel": panel,
                    "family": k,
                    "arm": arm,
                    "mode": mode,
                    "model": name,
                    "request": receipts[key],
                    "first": int(fresh),
                    "origin": ["prior_r1", "prior_grid", "fix10"][sources.index(path)],
                    "input": r["usage"]["prompt_tokens"],
                    "output": r["usage"]["completion_tokens"],
                    "seconds": r["elapsed"],
                    "hit": grade(target(snap), ref)["hit"],
                    "parts": len(snap["parts"]),
                    **{
                        x: int(val[x])
                        for x in (
                            "parsed",
                            "correct",
                            "adopted",
                            "target",
                            "abstain",
                            "supported",
                        )
                    },
                }
            )
            if len(rows) % 25 == 0:
                print(name, len(rows), len(receipts), flush=True)
        write(out / ("fix10-" + name + ".csv"), rows)
        print(
            name,
            len(rows),
            len(receipts),
            sum(x["origin"] == "fix10" and x["first"] for x in rows),
            flush=True,
        )

    if verify:
        for name in ("qwen3_8b", "qwen25_15b"):
            execute(name, None)
    else:
        serial(
            root.parents[1] / "GEO-AUTONOMOUS-RD-004",
            Path(os.environ["GEO_MVP_SMALL_MODEL"]),
            execute,
        )


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:4]), verify="--verify" in sys.argv)
