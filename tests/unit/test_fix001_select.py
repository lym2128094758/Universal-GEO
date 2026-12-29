import pytest

from geo.studio.fix001_pool import profile_pool
from geo.studio.fix001_select import LABELS, oracle, select


def example():
    return profile_pool(
        "白鹭中心是一所成人教育学校。北海书院位于东路三号。星光服务台位于二楼。",
        ["白鹭中心有哪些课程？", "北海书院在哪里？"],
    )


def test_all_choices_exclude_a_high_gain_unsafe_row():
    p = example()
    bad = next(r for r in p["candidates"] if not r["eligible"])
    bad.update(eligible=True, scores=[1.0, 1.0])
    ch, _ = select(p)
    assert set(ch) == set(LABELS) and bad["id"] not in ch.values()
    assert "B12" not in ch


def test_loss_filters_are_not_safety_rules():
    p = example()
    r = next(r for r in p["candidates"][1:] if r["eligible"])
    p["candidates"] = [p["candidates"][0], r]
    r["scores"] = [0.1, -0.005]
    ch, _ = select(p)
    assert ch["B8"] == "noop" and ch["tolerant"] == r["id"] and ch["primary"] == r["id"]
    r["wp13"] = False
    assert set(select(p)[0].values()) == {"noop"}


def test_actual_oracle_only():
    z = oracle(
        [
            {"arm": k, "adopted": int(k == "B1"), "recommendable": int(k != "B1")}
            for k in ("B0", "B1", "B8")
        ]
    )
    assert z["measured_upper"] == 1 and z["safe_upper"] == 0 and z["vs_fixed"] == -1


def test_no_fallback():
    p = example()
    p["candidates"] = p["candidates"][1:]
    with pytest.raises(ValueError):
        select(p)
