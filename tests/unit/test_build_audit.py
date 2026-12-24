"""Offline receipt, replay and copy-guard regressions."""

import json

import pytest

from geo.build_audit import child, digest, replay_response
from geo.build_audit.__main__ import e_reason
from geo.build_audit.ledger import classify, response_class
from geo.verification.evidence_alignment import compare_evidence


def test_finish_and_visible_content_are_independent():
    assert classify("", "length", True) == "EMPTY_TRUNCATED"
    assert classify("正文", "length", False) == "VISIBLE_TRUNCATED"
    assert classify("{}", "stop", True) == "EMPTY_JSON"
    assert classify("{'a':1}", "stop", True) == "INVALID_JSON"
    assert classify("普通正文", "stop", False) == "TEXT"
    assert classify("  ", "stop", False) == "EMPTY_BODY"
    assert classify('{"x":1}', "stop", True) == "INVALID_EDIT_SCHEMA"


def test_quota_diagnosis_not_inherited_by_other_calls():
    item = {"outcome": "ERR_PROVIDER_HTTP_429", "returned": ""}
    assert response_class(item, None, {"http": 429, "quota": True}) == "HTTP_429_QUOTA"
    assert response_class(item, None, {}) == "HTTP_429_UNSPECIFIED"
    with pytest.raises(ValueError):
        response_class({"returned": "expected"}, None, {})


def test_exact_bytes_replay_rejects_forged_target_or_response():
    source = "重复\n重复"
    change = {"block_id": "second", "action": "replace", "new_text": "修改"}
    output = json.dumps({"plan_id": "p", "edits": [change], "cited_fact_ids": []})
    patch = {
        "plan_id": "p",
        "block_id": "second",
        "action": "replace",
        "before": "重复",
        "after": "修改",
        "replacement_sha256": digest("修改"),
        "cited_fact_ids": [],
        "original_byte_start": 7,
        "original_byte_end": 13,
        "original_content_sha256": digest("重复"),
    }
    receipt = {
        "is_mock": False,
        "source_sha256": digest(source),
        "generated_sha256": digest("重复\n修改"),
        "patches": [patch],
    }
    assert replay_response(source, [output], receipt) == "重复\n修改"
    with pytest.raises(ValueError):
        replay_response(source, [output.replace("second", "first")], receipt)
    with pytest.raises(ValueError):
        replay_response(source, [output], receipt | {"is_mock": True})
    patch.update(original_byte_start=0, original_byte_end=6)
    with pytest.raises(ValueError):
        replay_response(source, [output], receipt)


def test_repeated_lead_is_not_a_move():
    lead = "结论：甲班仅接受已登记人员。"
    original = "说明。\n\n" + lead
    duplicate = "说明。" + lead + "\n\n" + lead
    assert compare_evidence(original, duplicate)["status"] == "BLOCKED"
    assert compare_evidence(original, lead + "\n\n说明。")["status"] == "PASS"
    assert compare_evidence(duplicate, duplicate)["status"] == "PASS"


def test_distinguish_replan_failure_and_eligibility():
    assert (
        e_reason(
            [
                {
                    "reason": "NO_UNUSED_EXTERNAL_SLOT",
                    "offers": [{"error": "CONTINUATION_FROZEN_RANGE_UNRESOLVED"}],
                }
            ]
        )
        == "ALL_PROFILES_FROZEN_UNRESOLVED"
    )
    assert (
        e_reason([{"reason": "NO_UNUSED_EXTERNAL_SLOT", "offers": []}])
        == "NO_UNUSED_EXTERNAL_SLOT"
    )
    assert e_reason([]) == "FIRST_ROUND_FAILED"


def test_replay_does_not_follow_paths_out_of_evidence_root(tmp_path):
    with pytest.raises(ValueError):
        child(tmp_path, "../archive")
