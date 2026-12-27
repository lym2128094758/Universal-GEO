import pytest

from scripts.rd4_learning483 import study
from scripts.rd4_planning474 import reversible, select


def test_reversible_annotation_not_fabrication():
    t = "乙组已完成复核。"
    q = ["谁复核？", "何时？"]
    s = "\n\n问：" + q[0] + "\n答：" + t + "\n\n"
    x = {
        "text": s,
        "status": "PASS",
        "patch": {"start": 0, "end": len(t), "before": t, "after": s},
    }
    assert reversible(t, x, "E06", q)
    x["patch"]["after"] = x["text"] = s.replace("乙组", "甲组")
    assert not reversible(t, x, "E06", q)
    with pytest.raises(ValueError):
        study([{"family": "a"}], [{"family": "a"}], 137)


def test_negative_first_step():
    values = {"E00": [0, 0], "E06": [0, 0.1], "E09": [-0.1, 0], "E18": [0.5, 0.5]}
    picks, traces = select(
        values, "资料", ["何时？", "何地？"], dict.fromkeys(values, 0)
    )
    assert picks["MEMOIZED_DP"] == picks["EXHAUSTIVE_SEARCH"] == "E18"
    assert list(traces["MEMOIZED_DP"]["operations"]) == ["E09", "E18"]
    assert picks["GREEDY"] == "E06"
