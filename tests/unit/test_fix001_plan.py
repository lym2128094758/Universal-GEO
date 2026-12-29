from copy import deepcopy
from dataclasses import replace

import pytest

from geo.build_strategy import fingerprint
from geo.studio.fix001_eligibility import Scope
from geo.studio.fix001_plan import compare, delta, recover
from scripts.fix001_plan import cases, positive_controls, scenario, verify

TEXT, QUERIES = next(positive_controls())


def grant():
    return Scope(fingerprint(TEXT), True, True, True)


def test_nonlocal_conditions_do_not_become_approval():
    for case in cases("河源"):
        data = scenario(case, None)
        steps = data["steps"]
        assert len({x["after"]["text"] for x in steps} | {case[1]}) == 4
        assert all(not x["production"] and not x["path_eligible"] for x in steps)
        assert all(x["after"]["blocks"] and x["after"]["locations"] for x in steps)
        assert all(
            x["remaining"] == 512 - sum(y["delta_cost"] for y in steps[: i + 1])
            for i, x in enumerate(steps)
        )
        assert recover(case[1], steps) == case[1]
        bad = deepcopy(steps)
        bad[1]["after"]["text"] += "篡改"
        with pytest.raises(ValueError, match="checkpoint"):
            recover(case[1], bad)


@pytest.mark.parametrize(
    "kwargs",
    [{"active": False}, {"source": "stale"}, {"research": False}, {"frozen": True}],
)
def test_stale_or_revoked_grant(kwargs):
    with pytest.raises(PermissionError):
        compare(TEXT, QUERIES, lambda: replace(grant(), **kwargs))


def test_withdrawal_mid_search():
    count = 0

    def read():
        nonlocal count
        count += 1
        return replace(grant(), active=count <= 3)

    with pytest.raises(PermissionError):
        compare(TEXT, QUERIES, read)


def test_budget_rollback_and_missing_relation():
    data = compare(TEXT, QUERIES, grant, budget=1)
    assert len(data["nodes"]) == 1 and set(data["methods"].values()) == {0}
    data = compare(TEXT, QUERIES, grant)
    verify(data)
    assert all(
        not event["can_extend"]
        for event in data["events"]
        if event["operation"] == "E06"
    )
    assert data["methods"]["dp"] == data["methods"]["enumerate"]
    assert all(node["cost"] <= 512 for node in data["nodes"])
    with pytest.raises(ValueError):
        delta(TEXT, TEXT)
    with pytest.raises(ValueError):
        compare(TEXT, QUERIES, grant, depth=4)


def test_second_question_is_blocked_despite_whole_article_pass():
    from geo.studio.core002_patch import check
    from geo.studio.fix001_qa import relation

    result = compare(TEXT, QUERIES, grant, relation=relation, depth=2)
    first = result["methods"]["fixed"]
    assert first != 0
    node = result["nodes"][first]
    body = result["events"][node["chain"][0]]["after"]["text"]
    attempts = [
        ev
        for ev in result["events"]
        if ev["parent"] == first and ev["operation"] == "E06"
    ]
    assert attempts
    for ev in attempts:
        assert ev["whole"] == "PASS" and ev["inspect"]["wp13"]
        assert ev["inspect"]["gate"] == "REVIEW" and not ev["can_extend"]
        assert check(body, ev["after"]["text"], ev["targets"])[0] == "PASS"
        assert ev["key"] not in node["next"]


def test_corrected_slot_does_not_replace_the_frozen_comparator():
    from geo.studio.fix001_qa import relation

    _, t, qs, _, _ = list(cases("云川"))[2]
    data = compare(
        t,
        qs,
        lambda: Scope(fingerprint(t), True, True, True),
        relation=relation,
        depth=1,
    )
    both = [ev for ev in data["events"] if ev["targets"] == qs[1:]]
    assert any(ev["bound"] and ev["can_extend"] for ev in both)
    assert any(not ev["bound"] and not ev["can_extend"] for ev in both)
    chosen = data["nodes"][data["methods"]["fixed"]]
    assert not data["events"][chosen["chain"][0]]["bound"]
