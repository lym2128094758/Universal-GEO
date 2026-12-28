"""Preserve the first cohort. Supplement 40 independently without changing the primary test."""

import sys
from pathlib import Path

from scripts.bt_sample import prepare
from scripts.rd2_audit225 import read
from scripts.rd3_runner import freeze


def run(root):
    base = root.parents[1]
    prior = next(base.glob("GEO-ENGINE-V4/22_*"))
    assert not (prior / "ordinary").exists() and not (prior / "chosen").exists()
    spec = read(prior / "preregistration.json")
    freeze(
        root,
        {
            "preregistration.json": spec
            | {
                "population": "40 additional eligible new families, seed 43128. No topic quota. Original 260 primary unchanged, additional 40 descriptive only.",
                "seed": 43128,
            }
        },
    )
    extra = [
        next(base.glob("GEO-BREAKTHROUGH-001/" + k + "_*/sealed")) for k in ("11", "12")
    ] + [prior / "sealed"]
    prepare(base, root, extra=extra, per_topic=40, seed=43128, prefix="X", total=40)
    info = read(root / "pretrain-isolation.json")
    docs = read(root / "sealed/design.json")
    freeze(
        root,
        {
            "protocol-v2-r1.json": {
                "split": {r["id"]: "test" for r in docs},
                "inputs": info["hashes"],
            }
        },
    )
    print(len(docs), info["strata"])


if __name__ == "__main__":
    run(Path(sys.argv[1]))
