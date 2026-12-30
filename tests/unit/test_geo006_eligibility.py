"""Independent negative controls for the research-only segmentation adapter."""

from dataclasses import replace

import pytest

from geo.application import unified_competition as first
from geo.experiments import geo006_eligibility as gate
from scripts import geo006_inventory as audit

QUESTIONS = ("青枫公园在哪里？", "松江学院开设什么专业？")
LEAD = "青枫公园位于中山北路。"
REMAINDER = "古城公园位于东海路。松江学院是一所铁路工程学校。"


def sample(next_clause=""):
    c = first.Context(LEAD + next_clause + REMAINDER, QUESTIONS)
    # Independent expected edit. Only the first sentence is split.
    x = first.compile_candidate(c, "FOCUS", LEAD + "\n\n" + next_clause + REMAINDER)
    return c, x


def test_structural_receipt_no_heading_or_graph_promotion():
    c, x = sample()
    assert x.verification_status == "HARD_BLOCKED" and x.preconditions == (gate.PRIOR,)
    result = gate.eligibility(c, x)
    assert result["eligible"] and result["operation"] == gate.SPLIT
    assert gate.SPLIT not in first.registry().operations
    assert gate.PRIOR in first.registry().graph.combine(["STR_CORE_0011"], {}).issues
    assert first.registry().graph.combine(
        ["STR_CORE_0009", "STR_CORE_0011"], {}
    ).order == ("STR_CORE_0009", "STR_CORE_0011")
    assert first.registry().operations["OP_11C"].target_scope == "headings_only"
    proof = gate.prove_split(c, x)
    assert gate.validate_proof(c, x, proof)
    assert c.source.encode()[proof.start_byte : proof.end_byte] == LEAD.encode()
    assert first.replay(c.source, x) == LEAD + "\n\n" + REMAINDER
    assert first.score_candidates(c, first.replay(c.source, x), x.cost) == -2
    assert x.verification_status == "HARD_BLOCKED"


@pytest.mark.parametrize(
    "update",
    [
        {"article_version_id": "wrong"},
        {"evidence_id": "wrong"},
        {"candidate_id": "other"},
        {"source": "untrusted"},
        {"valid_on": "1990-01-01"},
        {"end_byte": 1},
        {"start_byte": 1},
        {"rule": "future"},
    ],
)
def test_reject_forged_proofs(update):
    c, x = sample()
    with pytest.raises(ValueError):
        gate.validate_proof(c, x, replace(gate.prove_split(c, x), **update))


@pytest.mark.parametrize(
    "extra",
    [
        "如果遇到暴雨则不得入园。",
        "参加者必须先预约。",
        "青枫公园位于西城。",
        "两个同名公园相距五公里。",
        "例外情况另行通知。",
        "仅限周末开放。",
        "前者仅在上午开放。",
        "当年公园关闭。",
    ],
)
def test_unbound_entities_and_qualifiers(extra):
    c, x = sample(extra)
    assert not gate.eligibility(c, x)["eligible"]


@pytest.mark.parametrize(
    "change",
    [
        {"frozen": ((1, 2),)},
        {"facts": ("unverified",)},
        {"expected_version": "expired"},
        {"permitted": False},
        {"platform": "other"},
        {"strategy_version": "stale"},
        {"questions": tuple(reversed(QUESTIONS))},
        {"chars": 1},
        {"paragraphs": 1},
    ],
)
def test_scope_and_budget(change):
    c, x = sample()
    assert not gate.eligibility(replace(c, **change), x)["eligible"]


def test_wrong_date_and_negative_receipts():
    c, x = sample()
    assert not gate.eligibility(c, x, as_of="2027-01-01")["eligible"]
    forged = first.compile_candidate(
        c, "FOCUS", LEAD.replace("北路", "南路") + "\n\n" + REMAINDER
    )
    assert not gate.eligibility(c, forged)["eligible"]
    for update in (
        {"article_version_id": "old"},
        {"authorized_fact_ids": ("fiction",)},
        {"score": 50},
        {"operation_ids": ("OP_09B",)},
        {"verification_status": "PENDING_REVIEW", "preconditions": (), "score": -2},
        {"candidate_id": "wrong"},
        {"cost": 0},
        {"output_digest": "wrong"},
    ):
        assert not gate.eligibility(c, x.model_copy(update=update))["eligible"]


def test_full_draft_veto_recomputed(monkeypatch):
    c, x = sample()
    monkeypatch.setattr(first, "_check", lambda *a: {"state": "HARD_BLOCK"})
    result = gate.eligibility(c, x)
    assert result["reason"] == "ADDITIONAL_VETO" and not result["eligible"]


def test_missing_verified_qa_still_blocked():
    c, x = sample()
    row = first.compile_candidate(c, "direct_answer", first.replay(c.source, x))
    assert "MISSING_FACT:verified_qa_fact" in row.preconditions
    assert "MISSING_PREREQUISITE:STR_CORE_0013:STR_CORE_0003" in row.preconditions
    assert not gate.eligibility(c, row)["eligible"]
    assert not gate.eligibility(
        c,
        row.model_copy(
            update={
                "preconditions": (),
                "verification_status": "PENDING_REVIEW",
                "score": 1,
            }
        ),
    )["eligible"]


@pytest.mark.parametrize(
    "n,chars,paragraphs,expected",
    [
        (40, 2, 3, (0, 0, 0)),
        (40, 1, 3, (1, 0, 0)),
        (24, 2, 3, (0, 1, 0)),
        (25, 2, 3, (0, 0, 0)),
        (40, 2, 2, (0, 0, 1)),
        (24, 1, 2, (1, 1, 1)),
    ],
)
def test_edit_boundaries(n, chars, paragraphs, expected):
    # Reconstruct an isolated two-character splice to avoid relying on Studio's
    # source-scope stop for short documents. The local budget function only reads the delta.
    base, x = sample()
    s = "".join(chr(0x4E00 + i) for i in range(n))
    t = s[:3] + "\n\n" + s[3:]
    c = replace(base, source=s, chars=chars, paragraphs=paragraphs)
    y = x.model_copy(
        update={
            "article_version_id": first.digest(s),
            "output_digest": first.digest(t),
            "target_blocks": first.patch(s, t),
            "cost": 2,
        }
    )
    b = gate.budget_components(c, y)
    assert (
        tuple(b[v] for v in ("char_over", "ratio_over", "paragraph_over")) == expected
    )


def test_movement_and_copy_are_not_equivalent():
    c, x = sample()
    s = c.source
    t = REMAINDER + "\n\n" + LEAD
    y = x.model_copy(
        update={
            "output_digest": first.digest(t),
            "target_blocks": first.patch(s, t),
            "cost": 2 * len(LEAD) + 2,
        }
    )
    b = gate.budget_components(c, y)
    assert b["exact_moved_chars"] == len(REMAINDER) and not b["double_charge_exact"]
    t = REMAINDER + "\n\n" + s
    y = x.model_copy(
        update={
            "output_digest": first.digest(t),
            "target_blocks": first.patch(s, t),
            "cost": len(REMAINDER) + 2,
        }
    )
    assert gate.budget_components(c, y)["exact_moved_chars"] == 0


def test_registry_audit_and_frozen_loss_checks():
    parents, ops = audit.inventory()
    assert (
        len(parents) == 18
        and sum(p["executors"] for p in parents) == 42
        and len(ops) == 62
    )
    assert len(audit.safety()) == 165
    pool = audit.rows(audit.OUT / "pool.csv")
    slots = audit.rows(audit.DEST / "loss_slots.csv")
    budget = audit.rows(audit.DEST / "budget_components.csv")
    rows, summary = audit.summarize(pool, slots, budget)
    assert len(rows) == 275 and len(summary) == 160
    assert [x["family"] for x in summary if x["old_eligible_parents"] >= 2] == ["R019"]
    assert sum(int(r["only_budget"]) for r in budget) == 42
    assert all(
        r["ratio_over"] == "1" and r["paragraph_over"] == "0"
        for r in budget
        if r["only_budget"] == "1"
    )
    assert sum(x["shadow_eligible"] for x in summary) == 27
    assert sum(r["method"] == "FOCUS" and r["single"] == gate.PRIOR for r in rows) == 67
    altered = [dict(r) for r in slots]
    affected = next(x for x in altered if x["proof_present"] == "1")
    affected["proof_present"] = "0"
    with pytest.raises(ValueError):
        audit.summarize(pool, altered, budget)
    with pytest.raises(ValueError):
        audit.summarize(pool, slots, budget[1:])


def test_repeated_glyph_alignment_overcharges_simple_insertion():
    c, x = sample()
    s = "甲" * 40
    t = s[:3] + "\n\n" + s[3:]
    y = x.model_copy(
        update={
            "article_version_id": first.digest(s),
            "output_digest": first.digest(t),
            "target_blocks": first.patch(s, t),
            "cost": 8,
        }
    )
    audit_record = gate.budget_components(replace(c, source=s), y)
    assert audit_record["charged"] == 8
    assert len(t) - len(s) == 2 and audit_record["ratio_over"]
