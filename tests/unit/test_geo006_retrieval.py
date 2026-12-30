import pytest

from scripts.geo001_recount import rows
from scripts.geo006_audit import EXT
from scripts.geo006_retrieval import measure, validate


class Units:
    @staticmethod
    def prefix(text, n):
        return text[:n]

    count = staticmethod(len)


def test_identical_rival_cannot_prove_target():
    blocks = {"C0": "同文", "T0": "同文"}
    assert measure(Units(), blocks, ["C0", "T0"], "同文") == (2, 0, 2)
    assert measure(Units(), blocks, ["T0", "C0"], "同文") == (1, 1, 2)


def test_ranked_but_truncated():
    blocks = {"C0": "甲" * 255, "T0": "目标"}
    assert measure(Units(), blocks, ["C0", "T0"], "目标") == (2, 0, 256)
    with pytest.raises(ValueError):
        measure(Units(), blocks, ["T0", "T0"], "目标")


def test_frozen_rankings_and_projection():
    data = rows(EXT / "retrieval.csv")
    assert len(data) == 114
    validate(data)
    with pytest.raises(ValueError):
        validate(data[1:])
    with pytest.raises(ValueError):
        validate(data + [data[0]])
    next(x for x in data if x["engine"] == "GE-02")["rank"] = "100"
    with pytest.raises(ValueError):
        validate(data)
