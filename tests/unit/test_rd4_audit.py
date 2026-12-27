import pytest

from scripts.rd4_audit402 import holm, table


def test_matching_not_margins():
    a = table([(1, 1)] * 4 + [(0, 1)] * 6 + [(0, 0)] * 4)
    b = table([(0, 1)] * 10 + [(1, 0)] * 4)
    assert a["delta"] == b["delta"] and a["p"] < b["p"]
    assert a["p"] == 0.03125 and b["both"] == 0
    holm([a, b])
    assert a["holm"] == 0.0625
    assert table([(1, 1)])["p"] == 1
    with pytest.raises(ValueError):
        table([(None, 0)])
