"""Anonymous two-order reviews are diagnostics, never evidence of consent."""

import json

import pytest

from geo.studio.bt5_gateway import atomic, request
from scripts import bt5_blind as blind


def example():
    doc = {
        "id": "hidden-marker",
        "text": "资料。",
        "questions": ["依据？"],
        "generator": "secret-generator",
        "approval": True,
    }
    return blind.pair(doc, "historical", "左侧原句。", "右侧原句。", "P01")


def response(pref="L", left="OK", right="ERROR", why="FACT"):
    value = {"left": left, "right": right, "preference": pref, "reason": why}
    return {
        "status": "complete",
        "finish": "stop",
        "raw": json.dumps(value),
        "parsed": value,
    }


def test_nothing_identifying_in_single_turn():
    p = example()
    for i in (0, 1):
        text = blind.prompt_for(p, i)
        assert not any(
            k in text
            for k in [
                "P01",
                "hidden-marker",
                "secret-generator",
                "historical",
                "approval",
                "qwen",
                "策略",
                "排名",
            ]
        )
        payload = json.loads(text[text.index("{") :])
        assert set(payload) == {"依据", "问题", "左文", "右文"}
        assert payload["左文"] == p["texts"][i]
        assert payload["右文"] == p["texts"][1 - i]


def test_swap_recovers_factual_identity_and_preference():
    a = blind.decode(response(), 0)
    b = blind.decode(response("R", "ERROR", "OK"), 1)
    assert a["vote"] == b["vote"] == "X"
    assert (a["X"], a["Y"]) == (b["X"], b["Y"]) == ("OK", "ERROR")
    assert a["first_vote"] != b["first_vote"]


@pytest.mark.parametrize(
    "r,state",
    [
        (response("unknown"), "invalid"),
        (response(why="good"), "invalid"),
        (response("UNKNOWN"), "uncertain"),
        (response("REFUSE"), "refused"),
        (response("L", "yes"), "invalid"),
        (response("TIE", why="EQUAL"), "rated"),
        (response() | {"raw": "{}"}, "invalid"),
        (response() | {"finish": "length"}, "invalid"),
        (response() | {"raw": '{"left":"ERROR",' + response()["raw"][1:]}, "invalid"),
        ({"status": "incomplete"}, "incomplete"),
        ({"status": "unavailable"}, "unavailable"),
    ],
)
def test_invalid_or_non_decision_is_never_counted(r, state):
    assert blind.decode(r, 0)["state"] == state


def test_missing_not_disagreement(tmp_path):
    data = {"cases": [example()]}
    rows = blind.audit(data, tmp_path)
    s = blind.summarize(rows)
    assert s["same_order_model_agreement"]["rate"] is None
    assert s["any_dispute"]["rate"] is None
    assert s["all_four_rated"]["rate"] == 0
    with pytest.raises(ValueError):
        blind.summarize(rows[:-1])


def test_left_bias_not_agreement(tmp_path):
    rows = blind.audit({"cases": [example()]}, tmp_path)
    for r in rows:
        r.update(blind.decode(response(), int(r["left"] == "Y")))
    s = blind.summarize(rows)
    for j in s["judges"].values():
        assert j["always_left"]["rate"] == 1
        assert j["swap_agreement"]["rate"] == 0
    assert s["same_order_model_agreement"]["rate"] == 1
    assert s["any_dispute"]["rate"] == 1
    rows[0].update(state="refused")
    assert blind.summarize(rows)["any_dispute"]["rate"] is None


def test_wrong_receipt_cannot_be_reused(tmp_path):
    case = example()
    data = {
        "cases": [case],
        "pins": dict(zip(blind.MODELS, ["v-one", "v-two"], strict=True)),
    }
    m = blind.MODELS[0]
    calls = []

    class Conn:
        def post(self, path, *, json, timeout):
            assert len(json["messages"]) == 1
            calls.append(json["messages"][0])
            return self

        def raise_for_status(self):
            pass

        def json(self):
            return {
                "choices": [
                    {"message": {"content": response()["raw"]}, "finish_reason": "stop"}
                ]
            }

    def ask(i):
        return request(
            lambda: (Conn(), {"version": "v-one"}),
            m,
            "v-one",
            "SEMANTIC_REVIEW",
            blind.prompt_for(case, case["first"] ^ i),
            revision=blind.REVISION,
            limit=blind.LIMIT,
            fields=blind.FIELDS,
            cache=tmp_path / "cache",
        )

    a = ask(0)
    assert ask(0)["cached"]
    b = ask(1)
    assert len(calls) == 2 and a["key"] != b["key"]
    path = tmp_path / m / "P01-0.json"
    atomic(path, a)
    assert blind.audit(data, tmp_path)[0]["state"] == "rated"
    atomic(path, b)
    with pytest.raises(ValueError, match="drift"):
        blind.audit(data, tmp_path)


def test_frozen_input_is_idempotent_and_cannot_be_replaced(tmp_path):
    target = tmp_path / "frozen.json"
    blind.write_once(target, example())
    blind.write_once(target, example())
    with pytest.raises(ValueError):
        blind.write_once(target, example() | {"source": "新内容"})
    assert blind.read(target) == example()


def test_missing_incomplete_and_identity_mismatch(tmp_path):
    d = {"id": "F001", "text": "原文", "questions": ["问题"]}
    assert blind.generated(tmp_path, d, "B", "v") == (None, "missing")
    row = {
        "id": "F001",
        "source": "原文",
        "questions": ["问题"],
        "publish": False,
        "complete": False,
        "arm": "B",
        "version": "v",
        "model": blind.MODELS[1],
        "partial": ["incomplete"],
    }
    atomic(tmp_path / "F001-B.json", row)
    assert blind.generated(tmp_path, d, "B", "v") == (None, "incomplete")
    with pytest.raises(ValueError):
        blind.generated(tmp_path, d, "B", "another")


def test_exact_source_misflag_is_reproducible_without_gold():
    case = example()
    case["texts"][1] = case["source"]
    row = {"code": case["code"], "state": "rated", "X": "ERROR", "Y": "ERROR"}
    assert blind.copy_errors([case], [row]) == [
        row | {"copy": "Y", "error_type": "verbatim_source_flagged"}
    ]
    assert blind.copy_errors([case], [row | {"state": "uncertain"}]) == []
