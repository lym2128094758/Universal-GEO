"""Exact replay tests are not natural-language gold judgements."""

import pytest

from geo.studio.bt3_transform import proof
from scripts.bt3_safety import cases


def test_paired_replay_controls():
    seen = set()
    for split, name, source, op, rr, qs, clean, bad in cases():
        assert (split, name) not in seen
        seen.add((split, name))
        assert proof(source, clean, op, rr, qs)["state"]
        with pytest.raises(ValueError):
            proof(source, bad, op, rr, qs)
    assert len(seen) == 63
