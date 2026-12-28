"""Freeze hypotheses and power before selecting the next independent cohort."""

import sys
from pathlib import Path

import numpy as np
from scipy.stats import binom

from scripts.rd3_runner import file_hash, freeze


def register(out):
    rng = np.random.default_rng(18501)
    power = []
    for n in [120, 180, 204, 300, 400]:
        for win, loss in [(22, 8), (23, 10), (18.5, 11.5)]:
            a, b, _ = rng.multinomial(
                n, [win / 180, loss / 180, 1 - (win + loss) / 180], size=30000
            ).T
            p = 2 * binom.cdf(np.minimum(a, b), a + b, 0.5)
            power.append(
                {
                    "n": n,
                    "expected_difference": (win - loss) / 180,
                    "power": float((p <= 0.05).mean()),
                }
            )
    cfg = {
        "H1": "sole primary: first hidden natural question strict adopted, A3 policy minus original, two-sided exact discordant sign at .05, require positive delta",
        "H2": "secondary first correct",
        "H3": "secondary second hidden adopted, available pairs",
        "H4": "secondary original-position E06 vs gap F13, identical families with gap, first adopted",
        "H5": "exploratory length <=1000 vs longer, BM25 vs fixed order (retrieval coverage separately); no confirmatory subgroup claims",
        "multiplicity": "One primary. Holm over H2-H4; all others descriptive. Family paired bootstrap 10000 seed 73027. Report failures as zero and both parsed sensitivity.",
        "population": "DRCD official training, filtered as V2 preparation, also remove V2/V3 whole design and registered questions. First 34 per topic after seeded shuffle, up to 204. Do not balance on outcomes. CMRC previously indexed: separate historical transfer only, first 24 eligible disjoint from earlier main trials, never pool.",
        "seed": 18501,
        "model": "Qwen2.5 1.5B Q4_K_M pinned RD4-P1. seed 137 temp 0 answer 165. Additional Qwen3 8B first 4 per sector on A0 and A3.",
        "environment": "GE-02 paragraph 256 two same-stratum cyclic peers, fixed ordering, standard prompt and rd4_score471 alias/quote. GE-01 secondary.",
        "choices": "Only two design questions. A0, raw E06, A3 per V2 eligibility, ordinary GEO first slot raw/gated, A7 V2 conservative, V3 auto, simple = A3 (highest correct+adopted among historical V2 A3,A4,A7, matched policy); raw gap. Additional common policy: both legacy checks PASS, complete design anchors and actual nonspace change else A0. No write permissions.",
        "stop": "Freeze before answers. Exhaust sample once, cache resume only on resource interruption or error. No optional stopping or model changes. Missing results stay missing, incomplete primary not tested.",
        "power": power,
        "iterations": 30000,
        "hashes": {
            str(p): file_hash(Path(p))
            for p in [
                "scripts/rd4_score471.py",
                "scripts/engine_v2_pool.py",
                "scripts/engine_v3_trial.py",
                "src/geo/studio/rd4_interventions.py",
                "src/geo/studio/engine_v3_lab.py",
                "src/geo/build_lab/mvp_engine.py",
            ]
        },
    }
    print(freeze(out, {"preregistration.json": cfg}), power[6:9])


if __name__ == "__main__":
    register(Path(sys.argv[1]))
