"""Freeze historical comparators on the new design-only documents before evaluation."""

import sys
from pathlib import Path

from geo.studio.rd4_interventions import arms
from scripts.engine_v2_pool import pool
from scripts.engine_v3_trial import select
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash, freeze


def controls(d):
    data = pool(d)
    old, new = data["old"], data["new"]
    t = d["text"]
    opts = data["options"]
    a3 = opts.get("A3")
    return {
        "A0": t,
        "rawE06": arms(t, d["questions"])[1]["E06"]["text"],
        "A3": a3["text"] if a3 and a3["ranked"] else t,
        "V1": opts[old]["text"],
        "V2": opts[new]["text"],
        "V3": select(d)[0],
    }


def prepare(p):
    docs = read(p / "sealed/design.json")
    assert (
        file_hash(p / "sealed/design.json")
        == read(p / "protocol-v2-r1.json")["inputs"]["design.json"]
    )
    for d in docs:
        if (p / "STOP").exists():
            return
        f = d["id"] + ".json"
        if not (p / "reference" / f).exists():
            freeze(p / "reference", {f: controls(d)})
        print(f, flush=True)
    freeze(
        p,
        {
            "reference-lock.json": {
                d["id"]: file_hash(p / "reference" / (d["id"] + ".json")) for d in docs
            }
        },
    )


if __name__ == "__main__":
    prepare(Path(sys.argv[1]))
