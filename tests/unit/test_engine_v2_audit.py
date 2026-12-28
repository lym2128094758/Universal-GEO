from pathlib import Path

from scripts.engine_v2_audit import run


def test_recompute():
    assert run(Path("research/review/engine-v2-c")) == (1790, 562)
