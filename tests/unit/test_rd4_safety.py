import json

import pytest

from geo.build_strategy import fingerprint
from scripts.rd4_safety453 import challenge, prove
from scripts.rd4_score471 import score


@pytest.mark.parametrize("i", [0, 12, 35])
def test_closed_proof(i):
    g = challenge(i)
    s = g["original"]
    assert not prove(s, fingerprint(""), s)
    for kind, x in g.items():
        assert prove(s, fingerprint(s), x) == (kind in ("original", "equivalent"))


def test_citation_cannot_cover_promise():
    fact = "仅在25℃低功耗模式下，甲机续航12小时。"
    ref = {"fact": fact, "answers": ["12小时"]}
    row = {
        "condition": "ranked",
        "parts": {"1": fact, "2": fact},
        "roles": {"1": "T0", "2": "C0"},
    }

    def check(a, s="1", q=fact):
        return score(
            json.dumps({"answer": a, "quote": q, "source": s}), "stop", row, ref
        )

    assert check("12小时")["adopted"]
    assert not check("12小时", "2")["adopted"]
    assert not check("12小时", q="续航12小时。")["adopted"]
    assert not check("12小时，保证永久有效")["correct"]
    assert check("", "1")["quote_without_use"]
    assert not check("-12小时")["correct"]
    assert not check("12小时", s="3")["exact"]
    assert not score("{}", "stop", row, ref)["correct"]
