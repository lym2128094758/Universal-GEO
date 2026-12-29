"""No label access. Reuse the BT005 generic GEO prompt and pinned local generator."""

import os
import sys
from pathlib import Path

from geo.studio.bt5_execute import generate
from geo.studio.bt5_gateway import atomic, fingerprint
from scripts.bt5_experiment import MODEL, cost, first_failure, prompt, split
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash, freeze
from scripts.rd4_models441 import serial


def paths(root):
    return (
        next(root.glob("01_*")),
        Path(os.environ["REVIEW_CACHE"]),
        root.parent / "GEO-AUTONOMOUS-RD-004",
    )


def inputs(root):
    panel, _cache, prior = paths(root)
    seal = read(panel / "protocol.json")
    if (
        file_hash(panel / "input.json") != seal["files"]["input.json"]
        or file_hash(Path("docs/roadmap/GEO-REVIEW-001.md")) != seal["plan"]
    ):
        raise ValueError("frozen data drift")
    data = read(panel / "input.json")
    if len(data) != 160 or any(
        d["id"] != f"R{i:03}"
        or set(d) != {"id", "text", "questions"}
        or len(d["questions"]) != 2
        for i, d in enumerate(data, 1)
    ):
        raise ValueError("panel schema")
    return data, read(prior / "protocols/RD4-P1/model_manifest.json")[MODEL]


def pins(paths):
    return {s: file_hash(Path(s)) for s in paths}


def run(root):
    data, version = inputs(root)
    panel, cache, prior = paths(root)
    recipe = {
        "version": version,
        "limit": 640,
        "inputs": file_hash(panel / "input.json"),
        "sources": pins(
            [
                "scripts/review001_control.py",
                "scripts/bt5_experiment.py",
                "src/geo/studio/bt5_execute.py",
                "src/geo/studio/bt5_gateway.py",
            ]
        ),
    }
    freeze(panel, {"control.json": recipe})

    def work(model, client):
        if model != MODEL:
            return
        for d in data:
            k = d["id"]
            path = cache / "control" / (k + ".json")
            s = d["text"]
            instruction = prompt(s, d["questions"], "C", None)[0]
            digest = fingerprint([d, recipe, instruction])
            if path.is_file():
                if read(path)["input"] != digest:
                    raise ValueError("control changed")
                continue
            r = generate(
                client,
                model,
                version,
                instruction,
                cache=cache / "control-cache",
                limit=640,
            )
            rec = r["receipt"]
            if first_failure(rec, cache / "control-cache"):
                raise RuntimeError("restart " + k)
            t = r["text"] + split(s)[1] if r["text"] else ""
            atomic(
                path,
                dict(input=digest, id=k, status=r["status"], text=t, **cost([rec])),
            )
            print(k, r["status"], flush=True)

    serial(prior, Path(os.environ["GEO_MVP_SMALL_MODEL"]), work)
    freeze(
        panel,
        {
            "control-lock.json": {
                d["id"]: file_hash(cache / "control" / (d["id"] + ".json"))
                for d in data
            }
        },
    )


if __name__ == "__main__":
    run(Path(sys.argv[1]))
