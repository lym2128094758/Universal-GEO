"""Cross-check functional probes, unsafe edits and inverse patch fencing."""

from collections import Counter
from copy import deepcopy

import pytest

from geo.build_strategy import execute, fingerprint
from geo.build_strategy.engine import rollback
from scripts.ops2_acceptance import OPS, check, specimen


def test_article_operations_and_function_specific_results():
    counts = Counter()
    for key, op in OPS.items():
        run = check(key)
        first = run["cases"][0]
        assert len({c["scenario"] for c in run["cases"][:7]}) == 7
        assert run["article"]["blocks"] > 4
        assert run["article"]["targets"]
        if first["output"]["changed"]:
            assert run["audit"]["patch"] == "MATCH"
            counts[op["route"]] += 1
        else:
            assert run["audit"] is None
        if op["route"] == "DETERMINISTIC":
            # Valid source changes outside the target must survive the edit.
            p = deepcopy(first["input"])
            p["text"] += "\n\n版次附记，本文供内部研讨。"
            p["version"] = fingerprint(p["text"])
            for fact in p.get("facts", []):
                fact["version"] = p["version"]
            second = execute(key, p)
            assert (
                second["text"]
                == first["output"]["text"] + "\n\n版次附记，本文供内部研讨。"
            ), key
    assert counts == {
        "MOVE": 2,
        "SUPPLEMENT": 5,
        "CONSTRAINED": 12,
        "DETERMINISTIC": 23,
    }


def test_regression_unit_suffix_signed_rate_and_protected_alias():
    def replace(key, pairs, value):
        p = specimen(key)
        for before, after in pairs.items():
            p["target"] = p["target"].replace(before, after)
            p["text"] = p["text"].replace(before, after)
        p["version"] = fingerprint(p["text"])
        p["facts"][0].update(value=value, version=p["version"])
        return execute(key, p)

    result = replace("OP_04B", {"16个": "16公斤", "24个": "24公斤"}, "斤")
    assert result["reason"] == "TABLE_UNIT_MISMATCH"
    assert (
        replace("OP_06A", {"16。": "16厘米。"}, "16米")["reason"] == "NUMERIC_MISMATCH"
    )
    assert (
        replace("OP_06C", {"增长": "下降"}, "由45%变为55%，相差10个百分点")["reason"]
        == "PERCENT_DIRECTION_MISMATCH"
    )
    p = specimen("OP_15C")
    p["signals"]["trademark"] = True
    assert execute("OP_15C", p)["reason"] == "PROTECTED_TRADEMARK"


def test_inverse_requires_exact_versions_and_unmodified_patch():
    for key in ("OP_01A", "OP_01B", "OP_04B", "OP_07C"):
        p = specimen(key)
        r = execute(key, p)
        assert rollback(p["text"], r["text"], r) == p["text"]
        for old, new in [(p["text"], r["text"] + "。"), (p["text"] + "。", r["text"])]:
            with pytest.raises(ValueError, match="DOCUMENT_CHANGED"):
                rollback(old, new, r)
        r["details"]["edits"][0][2] += "篡改"
        with pytest.raises(ValueError, match="INVALID_PATCH"):
            rollback(p["text"], r["text"], r)
