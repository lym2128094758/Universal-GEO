from statistics import mean

from scripts.bt_history import ROOT, table


def test_zeros_not_all_ties():
    d = ROOT / "breakthrough001"
    rows = table(d / "diagnostic.csv")
    assert len(rows) == 471
    assert sum(float(r["y"]) == 0 for r in rows) == 395
    assert (
        sum(r["reason"] == "parse_missing" and float(r["y"]) == 0 for r in rows) == 62
    )
    assert all(float(r["y"]) == (int(r["dc"]) + int(r["da"])) / 2 for r in rows)
    learn = table(d / "learning.csv")
    assert sum(int(r["permutation"]) > 0 for r in learn) == 20
    assert all(int(r["n"]) == 471 for r in learn)
    transfer = table(d / "source-transfer.csv")
    assert (
        len(transfer) == 24 and mean(float(r["zero_error"]) for r in transfer) == 0.125
    )
    assert len({r["family"] for r in rows} & {r["family"] for r in transfer}) == 0
