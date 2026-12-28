from math import comb

from scripts.bt_history import ROOT, table


def test_primary_and_transfer_receipts():
    base = ROOT / "breakthrough001"
    for scores, counts in [
        ("qwen25_15b", (204, 24, 36)),
        ("qwen3_8b", (24, 5, 7)),
        ("cmrc", None),
    ]:
        data = table(base / (scores + "-scores.csv"))
        idx = {(r["family"], r["arm"]): r for r in data if r["role"] == "0"}
        assert len(idx) == sum(r["role"] == "0" for r in data)
        families = {k for k, a in idx}
        if counts:
            assert (
                len(families),
                *(
                    sum(int(idx[k, a]["adopted"]) for k in families)
                    for a in ("A0", "A3")
                ),
            ) == counts
        else:
            assert len(families) == 24
        j = [
            int(idx[k, "A3"]["adopted"]) - int(idx[k, "A0"]["adopted"])
            for k in families
        ]
        w, l = j.count(1), j.count(-1)
        h = table(base / (scores + "-paired.csv"))[0]
        assert (int(h["win"]), int(h["loss"]), int(h["tie"])) == (w, l, j.count(0))
        assert float(h["p"]) == min(
            1, 2 * sum(comb(w + l, i) for i in range(min(w, l) + 1)) / 2 ** (w + l)
        )
        assert all(
            int(r["adopted"]) <= int(r["correct"]) <= int(r["parsed"]) for r in data
        )
        assert all(int(r["parsed"]) or not int(r["adopted"]) for r in data)
        assert int(table(base / (scores + "-recheck.csv"))[0]["assignments"]) == len(
            data
        )
