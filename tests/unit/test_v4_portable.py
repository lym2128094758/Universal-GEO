from pathlib import Path

import pytest

from scripts.v4_portable import compute, exact


def test_offline_paired_denominators():
    p = Path(__file__).resolve().parents[2] / "research/review/engine-v4"
    z = compute(p)
    assert z["joint"] == 21 and z["proved"] == 643
    primary = next(r for r in z["comparisons"] if r["n"] == 260 and r["vs"] == "A3")
    assert [primary[k] for k in ("v4", "baseline", "win", "loss", "tie")] == [
        28,
        40,
        11,
        23,
        226,
    ]
    assert primary["p"] == pytest.approx(0.05761267291381955)
    assert exact(0, 0) == 1 and exact(7, 0) == 0.015625
    assert z["mae"]["hurdle"] > z["mae"]["zero"]
