"""Independently verify the diagnostic cohorts and their exposure boundaries."""

from collections import Counter

import pytest

from scripts import geo007_exposure as x
from scripts.geo007_verify import table


def history_inputs():
    return table("transfer_pairs.csv"), table("transfer_blocks.csv")


def toy_inputs():
    return table("controls_offers.csv"), table("controls_inputs.csv")


def test_all_late_competitor_exhaustion_is_a_prefix_measurement():
    data = x.historical(*history_inputs())
    assert len(data) == 36
    assert Counter(r["path"] for r in data) == {
        "FIRST_TARGET": 28,
        "COMPETITOR_FINISH": 5,
        "VISIBLE": 3,
    }
    assert {
        (r["family"], r["question"], r["prior_kept"])
        for r in data
        if r["path"] == "COMPETITOR_FINISH"
    } == {
        ("R071", "1", "200|56"),
        ("R071", "3", "200|56"),
        *(("R147", q, "243|13") for q in "123"),
    }
    assert Counter((r["before"], r["after"]) for r in data) == {
        ("FULL", "FULL"): 3,
        ("FULL", "OUT"): 24,
        ("OUT", "OUT"): 9,
    }
    assert sum(r["scope"] == "HISTORICAL" for r in data) == 12


@pytest.mark.parametrize(
    "drift", ["missing", "duplicate", "wrong_rank", "over", "spare", "unfunded"]
)
def test_budget_story_requires_rank_and_spending(drift):
    pairs, blocks = history_inputs()
    head = next(
        r
        for r in blocks
        if (r["family"], r["ordinal"], r["question"], r["rank"])
        == ("R016", "2", "1", "1")
    )
    if drift == "missing":
        pairs.pop()
    elif drift == "duplicate":
        pairs.append(pairs[0])
    elif drift == "wrong_rank":
        pairs[0]["after_rank"] = "2"
    elif drift == "over":
        head["kept_tokens"] = "257"
    elif drift == "spare":
        head["kept_tokens"] = "255"
    else:
        next(
            r
            for r in blocks
            if (r["family"], r["ordinal"], r["question"], r["rank"])
            == ("R016", "2", "3", "1")
        )["kept_tokens"] = "0"
    with pytest.raises(ValueError):
        x.historical(pairs, blocks)


def test_controlled_parents_are_counted_after_selection():
    data = x.controlled(*toy_inputs())
    assert len(data) == 24 and len({r["case"] for r in data}) == 12
    assert Counter((r["q"], r["pattern"]) for r in data) == {
        ("1", "DISTINCT"): 7,
        ("1", "LEAD_ONLY"): 5,
        ("2", "LEAD_ONLY"): 9,
        ("2", "IDENTICAL"): 3,
    }
    assert sum(int(r["index_rebind_only"]) for r in data) == 12
    assert all(
        (r["no_target_anywhere"] == "1") == (r["pattern"] == "IDENTICAL") for r in data
    )
    assert sum(r["anchors"] == "0|1|0" for r in data) == 8


@pytest.mark.parametrize(
    "drift",
    [
        "duplicate",
        "missing_q",
        "veto",
        "same_parent",
        "same_body",
        "prompt",
        "rejected",
    ],
)
def test_no_fixture_padding_or_source_rebinding_as_input_gain(drift):
    offers, links = toy_inputs()
    picked = next(r for r in offers if r["selection"] == "1")
    selected = next(
        r
        for r in links
        if (r["case"], r["ordinal"]) == (picked["case"], picked["ordinal"])
    )
    if drift == "duplicate":
        offers.append(picked)
    elif drift == "missing_q":
        links.remove(selected)
    elif drift == "veto":
        picked["eligible"] = "0"
    elif drift == "same_parent":
        picked["parent"] = "STR_CORE_0009"
    elif drift == "same_body":
        picked["body"] = "B0"
    elif drift == "prompt":
        selected["prompt"] = "M0"
    else:
        selected["picker_input"] = "0"
    with pytest.raises(ValueError):
        x.controlled(offers, links)
