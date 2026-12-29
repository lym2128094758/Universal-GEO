from dataclasses import replace

import pytest

from geo.build_strategy import fingerprint
from geo.studio.fix001_eligibility import Attestation, Scope, evaluate

T = "星海中心设在东区。"
V = "星海中心设在东区。\n"
S = Scope(fingerprint(T), True, True, True)
A = Attestation(S.source, fingerprint(V), "reviewer", "audit", True, True, True)


def judge(scope=S, **kw):
    return evaluate(
        T,
        V,
        scope,
        **(
            {
                "evidence": True,
                "replayed": True,
                "gate": "PASS",
                "wp": True,
                "proof": "AUTO_PASS",
                "anchors": True,
                "cost": 0.1,
            }
            | kw
        ),
    )


@pytest.mark.parametrize(
    "field,value,level",
    [
        ("research", False, 0),
        ("active", False, 0),
        ("source", "stale", 0),
        ("frozen", True, 1),
        ("review", False, 1),
        ("recommend", False, 2),
    ],
)
def test_grant(field, value, level):
    x = judge(replace(S, **{field: value}), approval=A)
    assert x["level"] == level and not any(
        x[k] for k in ("save", "publish", "export", "train", "draft")
    )


@pytest.mark.parametrize(
    "field,value,level",
    [
        ("evidence", False, 0),
        ("replayed", False, 0),
        ("gate", "BLOCK", 1),
        ("gate", "REVIEW", 1),
        ("wp", False, 1),
        ("proof", "HARD_BLOCK", 1),
        ("proof", "REVIEW_REQUIRED", 2),
        ("issues", ["STALE"], 2),
        ("cost", float("nan"), 2),
        ("anchors", False, 2),
    ],
)
def test_all_evaluated(field, value, level):
    x = judge(**{field: value})
    assert x["level"] == level and x["failures"]["L4"] and not x["save"]
    assert judge(gate="BLOCK", proof="HARD_BLOCK")["experiment"] == "isolated_negative"


def test_server_attestation_only():
    assert judge()["level"] == 3
    assert judge(approval=A)["level"] == 4
    for a in (
        vars(A),
        replace(A, actor=" "),
        replace(A, current=False),
        replace(A, candidate="other"),
        replace(A, business_grant=False),
        replace(A, source="old"),
        replace(A, approved=False),
    ):
        assert not judge(approval=a)["publish"]
    with pytest.raises(TypeError):
        judge(vars(S))
