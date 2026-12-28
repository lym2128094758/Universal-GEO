from collections import defaultdict

from scripts.bt_history import ROOT, table
from scripts.bt_policy import choose


def test_identical_candidates_and_folds():
    root = ROOT / "breakthrough001"
    menu = table(root / "menu.csv")
    groups = defaultdict(dict)
    for x in menu:
        groups[x["family"]][x["arm"]] = x
    assert len(groups) == 120 and len(menu) == 591
    assert all(len({v["fold"] for v in g.values()}) == 1 for g in groups.values())
    picks = table(root / "decisions.csv")
    for r in picks:
        g = groups[r["family"]]
        assert r["arm"] in g
        if r["policy"] == "S15":
            assert float(g[r["arm"]]["y"]) == max(float(x["y"]) for x in g.values())
    for p in table(root / "policies.csv"):
        rows = [r for r in picks if r["policy"] == p["policy"]]
        assert len(rows) == 120
        assert all(
            sum(int(r[k]) for r in rows) == int(p[k])
            for k in ["correct", "strict", "edited", "missed"]
        )


def test_strict_vs_tolerance():
    origin = {"arm": "A0", "a": 0, "b": 0, "probe": 0, "cost": 0}
    candidate = {"arm": "A3", "a": 0.1, "b": 0.01, "probe": -0.02, "cost": 1}
    assert choose([origin, candidate], 8, 0)[0] == origin
    assert choose([origin, candidate], 8, 0.025)[0] == candidate
