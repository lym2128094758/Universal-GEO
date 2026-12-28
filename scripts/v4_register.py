"""Select a fresh panel without assigning test outcomes or exposing queries to the editor."""

import sys
from math import sqrt
from pathlib import Path

import numpy as np
from scipy.stats import binom

from scripts.bt_sample import prepare
from scripts.rd2_audit225 import read
from scripts.rd3_runner import freeze


def register(root):
    rng = np.random.default_rng(43127)
    power = []
    for n in (120, 204, 300):
        for effect in (0.02, 0.04, 0.06):
            w, l, _ = rng.multinomial(
                n, [(0.1 + effect) / 2, (0.1 - effect) / 2, 0.9], size=30000
            ).T
            power.append(
                {
                    "n": n,
                    "difference": effect,
                    "power": float(
                        np.mean(2 * binom.cdf(np.minimum(w, l), w + l, 0.5) <= 0.05)
                    ),
                    "approx_mde": 2.802 * sqrt(0.1 / n),
                }
            )
    spec = {
        "version": "V4-R1",
        "seed": 43127,
        "population": "DRCD project-fresh, first 50 per topic after exclusions, 2 design, up to 2 hidden",
        "primary": "First hidden strict correct citation. V4 recommendation vs A3 policy. Positive difference and two-sided discordant exact p<.05. One complete pair per family. Parse failure zero.",
        "secondary": "Holm for A0 rawGEO V3 vs V4 on strict first. Second natural transfer on available pairs. Both parsed sensitivity. No pooling. Cluster bootstrap 10000, seed 73027.",
        "arm": "A0, raw plain, raw GEO, original E06, eligible A3, V1, V2, V3, V4, common-policy controls, shadow scorer. No oracle at selection.",
        "environment": "GE-02 paragraph 256, cyclic two peers per topic. Qwen2.5 1.5B temperature 0 seed 137. Qwen3 8B first six per topic. Retrieval grid on same stratified 36. Freeze candidates and software before opening hidden answers.",
        "stop": "Use all available eligible families up to 300. Stop after one pass. Resume missing only. No adaptation. If incomplete report descriptive only.",
        "power": power,
    }
    freeze(root, {"preregistration.json": spec})
    base = root.parents[1]
    extra = [
        next(base.glob("GEO-BREAKTHROUGH-001/" + k + "_*/sealed")) for k in ("11", "12")
    ]
    prepare(base, root, extra=extra, per_topic=50, seed=43127, prefix="N")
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
    print(len(docs), info["strata"], max(len(r["text"]) for r in docs), power[-3:])


if __name__ == "__main__":
    register(Path(sys.argv[1]))
