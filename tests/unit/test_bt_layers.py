from collections import Counter

from scripts.bt_history import ROOT, table


def test_trace_and_recalculate():
    base = ROOT / "breakthrough001"
    rows = table(base / "layers.csv")
    assert len({(r["family"], r["arm"], r["mode"]) for r in rows}) == len(rows) == 192
    for g in table(base / "layers-summary.csv"):
        s = [r for r in rows if r["arm"] == g["arm"] and r["mode"] == g["mode"]]
        assert len(s) == int(g["n"]) == 12
        for name in list(g)[3:]:
            assert int(g[name]) == sum(int(r[name] or 0) for r in s)
    idx = {
        (r["family"], r["arm"]): r
        for r in table(ROOT / "engine-v3-c/scores.csv")
        if r["model"] == "qwen25_15b" and r["role"] == "0"
    }
    keys = ["hit", "correct", "adopted"]
    c = Counter(
        tuple(int(idx[k, "A3"][m]) - int(x[m]) for m in keys)
        for (k, a), x in idx.items()
        if a == "A0"
    )
    assert c == {
        tuple(int(r[m]) for m in keys): int(r["n"])
        for r in table(base / "pathways.csv")
    }
    assert sum(c.values()) == 180
