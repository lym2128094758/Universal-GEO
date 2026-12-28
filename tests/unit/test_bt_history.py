from scripts.bt_history import recount, table


def test_historical_reconciliation(tmp_path):
    totals, rows = recount(tmp_path)
    assert [(r["correct"], r["adopted"]) for r in totals] == [
        (50, 25),
        (51, 33),
        (22, 8),
        (24, 9),
        (31, 8),
        (42, 19),
        (41, 17),
        (59, 20),
        (72, 34),
        (58, 26),
        (58, 20),
        (30, 11),
        (37, 14),
        (33, 13),
        (30, 11),
    ]
    changes = table(tmp_path / "fallback.csv")
    assert len(changes) == 15 and [
        r["family"] for r in changes if r["raw"] != r["policy"]
    ] == ["U022"]
    assert all(r["win"] + r["loss"] + r["tie"] == r["n"] for r in rows)
    assert [
        (r["win"], r["loss"]) for r in rows if r["role"] == "0" and r["subset"] == "all"
    ] == [(23, 10), (22, 8), (41, 7)]
