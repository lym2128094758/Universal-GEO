"""Regression guards for R1 paid recovery and independent evidence."""

from types import SimpleNamespace
from uuid import uuid4

import pytest

from geo.experiments.r1_gain import RESEARCH_WEIGHTS, Observation, gains
from geo.infrastructure.llm.adapter import (
    LLMRequest,
    LLMResponse,
    Message,
    Model,
    ModelError,
    Usage,
)
from geo.infrastructure.llm.attempt_journal import AttemptJournal
from geo.infrastructure.llm.router import Binding, ModelGateway, Router
from geo.verification.evidence_alignment import classify, compare_evidence


def test_equivalence_is_conservative_about_negation_and_time():
    first = "雾篱课仅接受年满16周岁的学员。开放至少2小时。"
    assert classify("开放至少2小时。", "开放不低于两小时。") == "RULE_EQUIVALENT"
    assert classify("开放至少2小时。", "开放至少3小时。") == "CONFLICT"
    assert (
        compare_evidence(first, first.replace("2小时", "3小时"))["status"] == "BLOCKED"
    )
    assert classify("收费45元。", "旧版已停止收费45元。") == "UNRESOLVED"
    assert (
        compare_evidence(first, first.replace("年满", "不足"))["status"]
        == "REVIEW_REQUIRED"
    )


def test_gain_rejects_missing_safety_and_rewards_no_duplicated_claims():
    base = dict.fromkeys(RESEARCH_WEIGHTS, 0.5) | {
        "fidelity": 1.0,
        "condition_retention": 1.0,
        "duplicate_ratio": 0.0,
    }
    root = Observation("PASS", "old", base)
    copied = Observation(
        "PASS",
        "other",
        base | {"duplicate_ratio": 0.1, "budget_evidence": 0.95},
        0.03,
        0.1,
        1,
    )
    assert gains(root, copied)["net"] < 0
    changed = Observation(
        "PASS", "other", base | {"condition_retention": None}, 0.03, 0.1, 1
    )
    assert gains(root, changed)["status"] == "UNKNOWN"
    restored = Observation("PASS", "old", base, 0.03, 0.1, 2)
    assert gains(root, restored)["content_gain"] == 0
    assert gains(root, restored)["net"] < 0
    assert gains(root, root)["net"] == 0


def test_paid_attempt_replays_and_pending_never_dispatches(tmp_path):
    model = Model(
        provider="external-fixture", name="fixed", config_version="1", external=True
    )
    request = LLMRequest(
        project_id=uuid4(),
        trace_id=uuid4(),
        task_type="generation",
        messages=(Message(role="user", content="虚构指引"),),
        max_tokens=64,
        prompt_template_version="r1-test",
    )
    tenant, provider_calls, settled = uuid4(), [], []
    journal = AttemptJournal(tmp_path / "dispatch.sqlite3")

    def invoke(wire, schema, timeout):
        provider_calls.append(wire.trace_id)
        return LLMResponse(
            text="已收到。",
            provider=model.provider,
            requested_model=model.name,
            model=model.name,
            model_config_version="1",
            prompt_template_version="r1-test",
            usage=Usage(prompt_tokens=6, completion_tokens=3),
            finish_reason="stop",
            latency_ms=11,
            trace_id=wire.trace_id,
        )

    def gateway(attempt_store):
        return ModelGateway(
            Router(
                {
                    "generation": (
                        Binding(model, SimpleNamespace(model=model, generate=invoke)),
                    )
                }
            ),
            SimpleNamespace(check=lambda *_: None),
            SimpleNamespace(
                reserve=lambda *_: SimpleNamespace(call_id=uuid4()),
                settle=lambda *args, **kwargs: settled.append(args),
            ),
            attempt_journal=attempt_store,
        )

    assert gateway(journal).generate(tenant, request) == gateway(
        AttemptJournal(journal.path)
    ).generate(tenant, request)
    assert len(provider_calls) == len(settled) == 1
    pending = request.model_copy(update={"trace_id": uuid4()})
    journal.begin(journal.key(pending, model, None, 0), uuid4())
    with pytest.raises(ModelError, match="RECONCILIATION_REQUIRED"):
        gateway(AttemptJournal(journal.path)).generate(tenant, pending)
    assert len(provider_calls) == len(settled) == 1


@pytest.mark.parametrize(
    "change",
    [
        ("|乙型|18小时|", "|乙型|36小时|"),
        ("![标记](a.png)", "![标记](b.png)"),
        ("> 不提供跨店退款", "> 提供跨店退款"),
    ],
)
def test_protected_markup_is_not_lost_from_evidence(change):
    before, after = change
    source = "办理时需要出示回执。\n\n" + before
    assert (
        compare_evidence(source, source.replace(before, after))["status"] == "BLOCKED"
    )


def test_new_unbound_heading_or_repeated_claim_omission_goes_to_review():
    original = "# 说明\n\n办理时需要出示回执。\n\n办理时需要出示回执。"
    assert (
        compare_evidence(original, original.replace("# 说明", "# 免费承诺"))["status"]
        == "REVIEW_REQUIRED"
    )
    assert (
        compare_evidence(original, original.rsplit("\n", 1)[0])["status"]
        == "REVIEW_REQUIRED"
    )
