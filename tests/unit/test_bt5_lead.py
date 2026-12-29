import json

import pytest

from scripts.bt5_lead import assemble, instruction

S = "甲馆2026年门票20元，仅限周末。乙馆免费。"
Q = ["甲馆票价多少？", "什么时间适用？"]


def test_lead_is_auditable_not_delivery():
    p, plan = instruction(S, Q)
    assert (
        S in p and all(q in p for q in Q) and json.dumps(plan, ensure_ascii=False) in p
    )
    z = assemble(
        S,
        Q,
        {
            "status": "complete",
            "parsed": {
                "lead": "甲馆2026年票价为20元，仅限周末。",
                "quote1": S.split("。")[0],
                "quote2": "",
            },
        },
    )
    assert (
        z["text"].endswith(S) and z["spans"] and not z["approved"] and z["final"] == S
    )


@pytest.mark.parametrize(
    "lead,why",
    [
        (S, "ECHO"),
        ("甲馆2026年门票200元，仅限周末。", "NEW_NUMBER"),
        ("甲馆收取门票20元。", "CHECK_QUALIFIERS"),
    ],
)
def test_never_accept_echo_missing_quote_or_price_change(lead, why):
    x = assemble(
        S,
        Q,
        {
            "status": "complete",
            "parsed": {"lead": lead, "quote1": "不存在的证据", "quote2": ""},
        },
    )
    assert why in x["issues"] and "QUOTE_UNBOUND" in x["issues"] and not x["review"]
    assert x["final"] == S and not x["approved"]


def test_incomplete_preserves_source():
    x = assemble(S, Q, {"status": "incomplete", "parsed": {"lead": "伪稿"}})
    assert not x["text"] and not x["review"] and x["final"] == S
