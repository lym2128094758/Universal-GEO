from scripts.bt_ceiling import TASKS, oracle
from scripts.bt_history import ROOT, table


def test_article_level_bound():
    rows = []
    for a, v in {"A0": [0, 0], "lead": [1, 0], "summary": [0, 1]}.items():
        for i, x in enumerate(v):
            rows.append(
                {
                    "family": "one",
                    "arm": a,
                    "role": i,
                    "correct": x,
                    "adopted": 0,
                    "structure": 1,
                    "joint": 1,
                    "legacy": 1,
                    "chosen": int(a == "A0"),
                }
            )
    _, s = oracle(rows)
    assert s[1]["correct"] == 1 and s[1]["query_upper"] == 2


def test_real_panel():
    d = ROOT / "breakthrough001"
    rows = table(d / "versions.csv")
    assert len({r["family"] for r in rows}) == 12
    assert set(TASKS) <= {r["arm"] for r in rows}
    _, s = oracle(rows)
    assert [{k: str(v) for k, v in r.items()} for r in s] == table(d / "ceilings.csv")
    assert all(r["correct"] + r["adopted"] <= r["query_upper"] for r in s)
    assert all(r["save"] == "0" for r in table(d / "executors.csv"))
