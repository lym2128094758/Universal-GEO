"""Public 010B regression."""

from scripts.geo010b_effects import effect, load
from scripts.geo010b_verify import verify


def test_public():
    verify()
    rows = load()
    assert round(effect(rows, "S")[1]["pp"], 10) == -2.2123893805
    assert round(effect(rows, "N")[1]["pp"], 10) == -2.6548672566
