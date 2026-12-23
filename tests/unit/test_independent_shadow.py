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
        == "REVIEW_REQUIRED"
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
