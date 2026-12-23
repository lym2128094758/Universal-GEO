from datetime import UTC, datetime
from hashlib import sha256
from pathlib import Path

from geo.decision.shadow_models import Verification
from geo.decision.shadow_semantic_gate import require_independent
from geo.verification.independent_shadow import (
    ClaimExtractor,
    Evidence,
    Inference,
    NLIResult,
    audit,
)

DATA = Path("configs/benchmark/geo_verify001_frozen.jsonl")


def test_frozen_manifest():
    assert (
        sha256(DATA.read_bytes().replace(b"\r\n", b"\n")).hexdigest()
        == (
            "4f25a1b31edadb9b02e6adc6dcf0d5243897d4a55333e0bca420ed674c41b728"  # pragma: allowlist secret
        )
    )


def test_independent_numeric_and_polarity():
    src = "### 服务\n\n山汐公司提供3次指导。山汐公司不提供现金补贴。".encode()
    candidate = src.replace(b"3", b"8").replace("不提供".encode(), "提供".encode())
    result = audit(src, candidate)
    assert result["status"] == "BLOCKED"
    assert {f["code"] for f in result["findings"]} >= {
        "NUMERIC_CONTRADICTION",
        "POLARITY_CONTRADICTION",
    }
    for claim in ClaimExtractor().extract(src):
        assert src[claim.start : claim.end].decode() == claim.text


def test_independent_cross_paragraph_revocation_while_replay_passes():
    src = "栖蓝公司提供预约导览。\n\n> 上述服务已取消。"
    candidate = f"**摘要：** ①栖蓝公司提供预约导览。\n\n{src}"

    class State:
        content = src

    check = require_independent(
        lambda *_: Verification(status="PASS", mode="SIMULATED")
    )
    result = check(State(), None, candidate, None)
    assert result.status == "BLOCKED"
    assert "LIFECYCLE_UPDATE" in result.findings


def test_valid_evidence_and_nli_are_not_interchangeable():
    now = datetime(2026, 1, 1, tzinfo=UTC)
    source = "本页为初版。".encode()
    claim = "栖蓝公司提供预约导览。".encode()
    valid = Evidence(claim, "authorized:1", True, now)
    expired = Evidence(claim, "authorized:1", True, now, now)
    assert audit(source, source + claim, as_of=now, facts=(valid,))["status"] == "PASS"
    assert (
        audit(source, source + claim, as_of=now, facts=(expired,))["status"]
        == "BLOCKED"
    )
    assert audit(source, source, as_of=now, revoked=True)["status"] == "BLOCKED"

    class MockNLI:
        version = "MOCK_TEST"
        real_model = False

        def infer(self, premise, hypothesis):
            return NLIResult(Inference.ENTAILMENT, 1.0)

    result = audit(claim, "栖蓝公司提供线上导览。".encode(), nli=MockNLI())
    assert result["status"] == "REVIEW_REQUIRED"
    assert result["nli"]["real_model"] is False


def test_limited_heading_and_safe_reordering():
    source = "## 首期历史安排\n\n栖蓝公司提供导览。\n\n## 附录\n\n客服归档。".encode()
    bad = "## 附录\n\n栖蓝公司提供导览。\n\n客服归档。".encode()
    good = "## 附录\n\n客服归档。\n\n## 首期历史安排\n\n栖蓝公司提供导览。".encode()
    assert audit(source, bad)["status"] == "BLOCKED"
    assert audit(source, good)["status"] == "PASS"


def test_deleting_unparsed_correction_requires_review():
    source = "青石站提供预约导览。\n\n上述服务已取消。".encode()
    candidate = "青石站提供预约导览。".encode()
    result = audit(source, candidate)
    assert result["status"] == "REVIEW_REQUIRED"
    issue = next(x for x in result["findings"] if x["code"] == "ORIGINAL_CLAIM_OMITTED")
    _, start, end = issue["source_spans"][0]
    assert source[start:end].decode() == "上述服务已取消。"


def test_planning_rechecks_anchor_and_fresh_authorization():
    from types import SimpleNamespace

    now = datetime(2026, 1, 1, tzinfo=UTC)
    original = "本说明于周五归档。"
    fact = "青石站提供预约导览。"
    state = SimpleNamespace(
        content=original,
        original_sha256=sha256(original.encode()).hexdigest(),
        as_of=now,
    )
    authorization = [Evidence(fact.encode(), "kb:2", True, now)]

    def formal(*_):
        return Verification(status="PASS", mode="SIMULATED")

    gate = require_independent(
        formal, original=original.encode(), evidence=lambda _: tuple(authorization)
    )
    first = original + fact
    assert gate(state, None, first, None).status == "PASS"
    state.content = first
    assert gate(state, None, first.replace("提供", "不提供"), None).status == "REVIEW"
    authorization[0] = Evidence(fact.encode(), "kb:2", False, now)
    result = gate(state, None, "\n" + first, None)
    assert result.status == "BLOCKED"
    assert "EVIDENCE_NOT_CURRENTLY_AUTHORIZED" in result.findings
    assert require_independent(formal)(state, None, first, None).status == "BLOCKED"


def test_independent_nli_error_cannot_pass():
    class FailingNLI:
        version = "failure-test"
        real_model = False

        def infer(self, premise, hypothesis):
            raise RuntimeError("unavailable")

    source = "青石站提供预约导览。"
    candidate = source.replace("预约", "线上")
    checked = audit(source.encode(), candidate.encode(), nli=FailingNLI())
    assert checked["status"] == "REVIEW_REQUIRED"
    assert checked["nli"]["status"] == "ERROR"
    assert "NLI_INFERENCE_FAILED" in {x["code"] for x in checked["findings"]}
