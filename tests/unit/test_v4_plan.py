import pytest

from geo.studio.engine_v4_decision import decide
from geo.studio.engine_v4_plan import expanded, graph, plans, prove_break, seam

T = "甲书店提供地图。乙书店提供画册。丙书店提供文具。"
Q = ["甲书店提供什么？", "乙书店提供什么？"]


def test_boundaries_and_empty_choice():
    n = T.index("乙")
    v = seam(T, n)
    assert prove_break(T, v, n)
    assert not prove_break(T, v.replace("乙", "丁"), n)
    assert not prove_break(T, T[:1] + "\n\n" + T[1:], 1)
    assert seam("甲负责。其余不变。", 4) is None
    out = expanded(T, Q, frozen=[(1, 3)])
    assert out["selected_id"] == "noop" and len(out["candidates"]) == 1


def test_decisions_ignore_unverified():
    out = expanded(T, Q)
    bad = out["candidates"][-1] | {"id": "unsafe", "scores": [1, 1], "wp13": False}
    out["candidates"].append(bad)
    result = decide(out)
    assert len(result["winners"]) == 8 and "unsafe" not in result["vectors"]
    assert result["winners"]["constrained"] == out["selected_id"]


def test_graph_real_states():
    g = graph(T, Q, 2)
    assert len(g) > 1 and max(z["depth"] for z in g) <= 2
    assert all(
        g[j]["cost"] > s["cost"] and g[j]["hash"] != s["hash"]
        for s in g
        for j in s["next"].values()
    )
    pytest.importorskip("ortools")
    z = plans(g)
    assert len(z) == 9 and z["dp"] == z["enumerate"] == z["astar"]
