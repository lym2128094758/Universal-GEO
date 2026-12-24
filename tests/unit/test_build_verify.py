from datetime import UTC, datetime, timedelta
from types import SimpleNamespace
from uuid import uuid4

import pytest

from geo.application.content_errors import ContentError
from geo.application.continuation import _advance_ranges, _freeze_inputs, _frozen_ir
from geo.application.verify_candidate import open_evidence_diagnostics
from geo.build_verify import verify
from geo.build_verify.benchmark import pairs
from geo.build_verify.nli import OfflineNLI, chunks, labels, pooled
from geo.verification.independent_shadow import Evidence, Inference, NLIResult


def test_patch_utf8_hash_and_duplicate_lock():
    text = "乙。\n乙。"
    update = {"start": 0, "end": 2, "before": "乙。", "after": "甲。"}
    result = verify(text, "甲。\n乙。", patches=[update], frozen=[[3, 5]])
    assert result["patch_status"] == "MATCH"
    assert result["status"] != "PASS"
    assert result["source_facts"][1]["start"] == 7
    assert verify(text, text, frozen=["乙。"])["status"] == "BLOCKED"
    assert verify(text, text, patches=[], frozen=[[3, 5]])["status"] == "PASS"
    assert verify(text, text, patches=[update])["status"] == "BLOCKED"
    assert verify(text, text, source_sha256="0" * 64)["status"] == "BLOCKED"
    assert verify(text, text, patches=[update, update])["status"] == "BLOCKED"
    assert (
        verify(text, "甲。\n乙。", patches=[update], frozen=[[0, 2]])["status"]
        == "BLOCKED"
    )
    with pytest.raises(ValueError):
        verify("", "")


def test_fact_revocation_and_exact_expiration():
    body = "设施已开放。"
    approved = "服务台提供雨伞。"
    now = datetime(2027, 1, 1, tzinfo=UTC)
    for granted, end, expected in [
        (True, now, "BLOCKED"),
        (False, None, "BLOCKED"),
        (True, None, "PASS"),
    ]:
        evidence = Evidence(
            approved.encode(), "archive", granted, now - timedelta(days=1), end
        )
        assert (
            verify(body, body + approved, authorized=[evidence], as_of=now)["status"]
            == expected
        )
    with pytest.raises(ValueError):
        verify(body, body, as_of=datetime(2027, 1, 1))


def test_owner_swap_time_and_normalization():
    original = "甲校接待10人。乙校接待20人。"
    out = verify(original, "甲校接待20人。乙校接待10人。")
    assert "OWNER_OR_RELATION_CHANGED" in {x["code"] for x in out["findings"]}
    assert verify("期限为2027年1月2日。", "期限为2027-01-02。")["status"] == "PASS"
    assert verify("甲班仅限成人。", "甲班面向所有人。")["status"] == "BLOCKED"


def test_frozen_nested_duplicate_cells_shift_and_fail_closed():
    version = SimpleNamespace(version_id=uuid4(), tenant_id=uuid4())
    text = "序。\n\n| 地区 | 人数 |\n| --- | --- |\n| 甲地 | 1 |\n| 乙地 | 1 |"
    raw = text.encode()
    ir = _frozen_ir(raw, version)
    rows = [
        {
            "block_type": b.block_type,
            "access": "FROZEN",
            "byte_start": b.source_byte_start,
            "byte_end": b.source_byte_end,
            "sha256": b.content_sha256,
        }
        for b in ir.blocks
        if b.block_type.startswith("TABLE")
    ]
    assert len(rows) > 5
    patch = {
        "original_byte_start": 0,
        "original_byte_end": len("序。".encode()),
        "before": "序。",
        "after": "前言。",
        "action": "replace",
    }
    after = text.replace("序。", "前言。").encode()
    ranges = _advance_ranges(raw, after, set(), rows, [patch])
    assert len(_freeze_inputs(after, version, ranges)) == 1
    with pytest.raises(ContentError):
        _advance_ranges(raw, after.replace(b"1", b"2", 1), set(), rows, [patch])
    with pytest.raises(ContentError):
        _freeze_inputs(raw, version, ranges)


def test_reordering_evidence_has_to_be_unique_and_is_only_a_hint():
    row = {"unsupported_candidate_claims": ["青松站的补办仅在东区受理。"]}
    evidence = {"e1": "青松站仅在东区受理补办。"}
    assert open_evidence_diagnostics(row, evidence)["reasons"] == [
        "REORDER_REVIEW_ONLY"
    ]
    assert not open_evidence_diagnostics(row, {"e1": "青松站仅在西区受理补办。"})[
        "review_hints"
    ]
    assert not open_evidence_diagnostics(row, evidence | {"e2": evidence["e1"]})[
        "review_hints"
    ]


def test_nli_no_model_does_not_generate_results(tmp_path):
    with pytest.raises(FileNotFoundError):
        OfflineNLI(tmp_path)
    config = {"id2label": {"0": "中立", "1": "蕴含", "2": "矛盾"}}
    assert labels(config)[1] == Inference.ENTAILMENT
    with pytest.raises(ValueError):
        labels({"id2label": {"0": "LABEL_0"}})
    premise = "甲地只接收现金。乙地不接受转账；另需出示证件。"
    pieces = list(chunks(premise, 5))
    assert "".join(pieces) == premise and max(map(len, pieces)) <= 5
    assert (
        pooled(
            [
                NLIResult(Inference.ENTAILMENT, 0.9),
                NLIResult(Inference.CONTRADICTION, 0.9),
            ]
        ).label
        == Inference.UNKNOWN
    )
    assert verify(premise, premise)["nli"]["status"] == "NOT_RUN"


def test_fixed_pair_inventory_has_no_overlapping_sources():
    records = list(pairs())
    assert len({r["original"] for r in records}) == 520
    assert len({r["kind"] for r in records}) == 26
    assert records == list(pairs()) and all(r["danger"] != r["safe"] for r in records)
