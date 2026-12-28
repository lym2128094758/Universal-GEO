from collections import Counter

from scripts.bt_funnel import flags
from scripts.bt_history import ROOT, table


def test_joint_then_gain():
    rows = table(ROOT / "breakthrough001/families.csv")
    assert Counter(r["reason"] for r in rows) == {
        "no_slot": 4,
        "edit": 5,
        "joint_rejected": 155,
        "flat": 11,
        "drop": 5,
    }
    c = table(ROOT / "breakthrough001/candidates.csv")
    assert len(c) == 2253 and sum(int(r["raw"]) for r in rows) == 2605
    for r in rows:
        g = [a for a in c if a["family"] == r["family"]]
        assert sum(int(x["cost"]) for x in g) == int(r["candidate_cost"])
        assert sum(x["legacy"] == "PASS" and x["shadow"] == "PROVED" for x in g) == int(
            r["joint"]
        )
    assert sum(int(r["only_drop"]) for r in rows) == 3
    assert [
        r["family"]
        for r in table(ROOT / "breakthrough001/replay.csv")
        if r["reason"] != "edit" and r["dc"] == "1"
    ] == ["T003", "T080", "T108"]


def test_zero_is_not_positive():
    s = flags(
        {
            "gate": {"wp13": "PASS", "shadow": "PROVED", "eligible": True},
            "changes": [0, 0, 0],
            "gain": 0,
            "non_target": 0,
            "eligible": True,
        }
    )
    assert s["zero"] and not s["positive"]
