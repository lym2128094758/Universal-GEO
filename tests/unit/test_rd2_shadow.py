from copy import deepcopy

import pytest

from scripts.rd2_shadow287 import governance, shadow


def test_governance_is_not_a_production_inference():
    g = governance()
    assert (
        g["states"] == 14
        and g["without_evidence"] + g["denied_without_evidence"] == 196
    )
    assert g["ope"] == "NOT_IDENTIFIED"


def test_no_replay_outcomes_used_as_neighbor_evidence():
    rows = [
        {
            "family": str(i),
            "sector": str(i % 3),
            "observations": {
                "O": {"used": 256, "union": 1},
                "M": {"union": int(i % 4 != 0)},
            },
        }
        for i in range(90)
    ]
    cards, stats = shadow(rows)
    labels = {x["family"] for x in cards}
    assert all(not set(x["examples"]) & labels for x in cards)
    changed = deepcopy(rows)
    for r in changed:
        if r["family"] in labels:
            r["observations"]["M"]["union"] = 0
    assert shadow(changed)[1]["prior"] == stats["prior"]
    with pytest.raises(ValueError, match="Duplicate"):
        shadow(rows + [rows[0]])
