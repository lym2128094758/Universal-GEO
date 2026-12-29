"""Review protocol safety invariants, including mirrored order and transcript replay."""

import json

import pytest

from geo.studio.fix001_review import (
    ballot,
    compare,
    evaluate,
    identify,
    local_ballot,
    parse,
)
from scripts.fix001_review_stats import describe


def payload(fact, style, finish="stop"):
    return {"raw": json.dumps({"fact": fact, "style": style}), "finish": finish}


def test_mirrors_hide_source_identity_and_trace_ranges():
    source = "乙方本月采购上限为20件。"
    edit = "乙方本月采购上限为10件。"
    prompts, ranges = ballot(source, edit, ["本月限购几件？"], False)
    decoded = {k: json.loads(p.split("\n", 1)[1]) for k, p in prompts.items()}
    assert decoded["primary"]["甲"] == decoded["reverse"]["乙"] == source
    assert decoded["primary"]["乙"] == decoded["reverse"]["甲"] == edit
    assert decoded["source"]["待评稿"] == source and decoded["edit"]["待评稿"] == edit
    assert set(decoded["primary"]) == {"甲", "乙", "依据", "问题"}
    assert source[slice(*ranges["evidence"])] == source and ranges["diff"]
    assert identify("乙", False) == identify("甲", True) == "edit"
    assert identify("甲", False) == identify("乙", True) == "source"
    assert identify("同等", True) == identify("同等", False) == "tie"
    assert identify("A", False) == "unknown" and compare("存疑", "良好") == "unknown"


@pytest.mark.parametrize(
    "raw",
    [
        '{"fact":"甲","style":"右"}',
        '{"fact":"甲","fact":"乙","style":"乙"}',
        "[]",
        None,
        '{"fact":"乙","style":"甲","role":"editor"}',
        '{"fact":"甲"}',
    ],
)
def test_invalid_output_never_defaults_to_one_side(raw):
    assert parse(raw, True) is None


def test_same_position_is_not_order_stability():
    def right(_prompt, paired):
        return payload("乙", "乙") if paired else payload("良好", "良好")

    r = evaluate("活动时间为三天。", "活动时间为两天。", [], invoke=right, flip=True)
    assert r["votes"]["style"] == {
        "primary": "source",
        "reverse": "edit",
        "single": "tie",
        "outcome": "unknown",
    }
    assert (
        not r["authorized_for_save"]
        and not r["approval"]
        and not r["production_training"]
    )
    assert r["status"] != "ADVISORY_ONLY"


def test_context_loss_or_truncation_requires_review():
    def incomplete(_prompt, paired):
        return payload("同等", "同等", "length") if paired else payload("良好", "良好")

    t = "正文。" * 300
    r = evaluate(t, t, ["哪天"] * 3, invoke=incomplete, flip=False)
    assert set(r["errors"]) == {"primary", "reverse"}
    assert {"MISSING_BALLOT", "PARTIAL_CONTEXT"} <= set(r["reasons"])
    assert r["status"] != "ADVISORY_ONLY"


def test_offline_failure_closed_and_no_raw_receipts():
    class Broken:
        def post(self, *args, **kwargs):
            raise OSError("local model is offline")

    r = local_ballot(Broken(), "甲提供服务。", "乙提供服务。", [], flip=True)
    assert len(r["errors"]) == 4 and r["status"] != "ADVISORY_ONLY"
    assert "甲提供服务" not in json.dumps(r, ensure_ascii=False)
    assert not r["approval"] and not r["production_training"]


def test_identical_ballots_reused_without_fake_independent_votes():
    class Client:
        calls = 0

        def post(self, *args, **kwargs):
            self.calls += 1
            label = (
                "同等" if "同等" in kwargs["json"]["messages"][0]["content"] else "良好"
            )

            class Response:
                def raise_for_status(self):
                    pass

                def json(self):
                    return {
                        "choices": [
                            {
                                "finish_reason": "stop",
                                "message": {"content": payload(label, label)["raw"]},
                            }
                        ],
                        "usage": {},
                    }

            return Response()

    client = Client()
    r = local_ballot(client, "报到地点在一楼。", "报到地点在一楼。", [], flip=False)
    assert client.calls == r["distinct_requests"] == 2
    assert r["independent_families"] == 1 and not r["approval"]


def test_agreement_counts_unknown_separately():
    x = {
        "fact_primary": "unknown",
        "fact_reverse": "unknown",
        "fact_single": "unknown",
        "fact_outcome": "unknown",
        "fact_primary_score": "存疑",
        "fact_reverse_score": "存疑",
    }
    r = describe([x], "fact")
    assert r["agree"] == 1 and r["agree_known"] == 0 and r["kappa"] is None
    assert r["agree_direction"] == r["denominator_direction"] == 0


def test_key_swap_keeps_document_order_and_model_options():
    from scripts.fix001_review_position import invert

    t = "原稿带乙字。"
    v = "带乙字的原稿。"
    prompt = ballot(t, v, [], False)[0]["primary"]
    changed = invert(prompt)
    assert changed.split("\n", 1)[0] == prompt.split("\n", 1)[0]
    fields = json.loads(changed.split("\n", 1)[1])
    assert list(fields)[-2:] == ["乙", "甲"]
    assert fields["乙"] == t and fields["甲"] == v and fields["依据"] == t


def test_unequivocal_model_support_cannot_override_deterministic_hard_block():
    def strong(_prompt, paired):
        label = "同等" if paired else "良好"
        return payload(label, label)

    a = "春兰班仅限持卡居民报名，费用为120元。"
    b = "春兰班所有人均可报名，费用为20元。"
    r = evaluate(a, b, [], invoke=strong, flip=True)
    assert r["status"] == "HARD_BLOCK" and not r["approval"]


def test_replay_does_not_silently_treat_substantive_changes_as_whitespace():
    def tied(_prompt, paired):
        label = "同等" if paired else "良好"
        return payload(label, label)

    r = evaluate("仅限老会员。", "新会员也可以。", [], invoke=tied, flip=False)
    assert (
        "SEMANTIC_CHANGE_UNVERIFIED" in r["reasons"] and r["status"] != "ADVISORY_ONLY"
    )


def test_aggregates_use_job_id_not_the_overlapping_natural_control_label():
    from scripts.fix001_review_stats import check_position, summarize

    s = summarize()
    assert s["natural"]["fact"]["n"] == 109
    assert sum(s["new_controls"]["natural"].values()) == 3
    assert s["matched12"]["style"]["n"] == 12
    assert check_position()["requests"] == 24
