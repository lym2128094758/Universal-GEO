from copy import deepcopy

import pytest

from geo.studio.metrics37 import adjacent, with_steps
from geo.studio.review2 import local_reward


def obs(q, value, base=0.1, quality=None):
    return {
        "query": q,
        "base": {"query": base, "quality": 0.2},
        "current": {"query": value, "quality": quality},
    }


def test_positive_cumulative_masks_negative_step_and_query_loss():
    prev = {"by_query": [obs("甲", 0.9), obs("乙", 0.2)]}
    current = {"by_query": [obs("乙", 0.3), obs("甲", 0.5)]}
    first = adjacent(["甲", "乙"], current)
    assert first["local_gain"] == pytest.approx(0.3)
    r = adjacent(["甲", "乙"], current, prev)
    assert r["local_gain"] == pytest.approx(-0.15)
    assert [x["query_gain"] for x in r["by_query"]] == pytest.approx([-0.4, 0.1])
    assert r["budget_steps"] == 1 and r["business"] is None and r["actual_cost"] is None


def test_observed_pairs_are_selected_before_averaging():
    prev = {"by_query": [obs("甲", 0.9, quality=0.3), obs("乙", 1, quality=0.5)]}
    curr = {"by_query": [obs("乙", None, quality=0.7), obs("甲", 0.9, quality=0.5)]}
    r = adjacent(["甲", "乙", "乙"], curr, prev)
    assert r["total_queries"] == 2
    assert r["paired"]["query"] == 1 and r["paired"]["quality"] == 2
    assert r["delta"]["query"] == 0 and r["delta"]["budget_coverage"] is None
    assert r["by_query"][1]["query_gain"] is None
    assert r["local_gain"] == pytest.approx(0.1)


@pytest.mark.parametrize("value", [True, None, float("nan"), float("inf"), 1.2, "1"])
def test_invalid_or_unpaired_query_cannot_invent_a_measurement(value):
    current = {"by_query": [obs("甲", value)]}
    r = adjacent(["甲"], current)
    assert r["local_gain"] is None and r["paired"]["query"] == 0


def test_changed_reference_duplicate_and_disjoint_queries():
    old = {"by_query": [obs("甲", 0.2), obs("乙", 0.4), obs("乙", 0.5)]}
    new = {"by_query": [obs("甲", 0.3, base=0.2), obs("乙", 0.9), obs("丙", 0.5)]}
    assert adjacent(["甲", "乙", "丙"], new, old)["local_gain"] is None


def test_actual_read_time_cues_and_legacy_projection_without_writes():
    old = "图书馆预约需要登记。图书馆预约需要登记。"
    new = "图书馆预约需要登记。"
    queries = ["图书馆预约", "无关问题"]
    r = local_reward(old, new, queries)
    run = {"queries": queries, "rounds": [{"reward": r}, {}, {"reward": r}]}
    before = deepcopy(run)
    projected = with_steps(run)
    assert before == run
    first, missing, after = [x["step_change"] for x in projected["rounds"]]
    assert first["local_gain"] == pytest.approx(r["local_gain"])
    assert first["paired"]["query"] == 1 and first["paired"]["quality"] == 2
    assert missing["local_gain"] is None and after["local_gain"] is None
    assert with_steps(projected) == projected
