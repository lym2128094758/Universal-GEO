from geo.studio.scope_release import review_reason, screen


def test_scope_future_denial_no_write():
    b = screen(
        "青岚社属于南城商会。档案复核组认定这个结论不成立。本条目的档案号为三十五。文献收录于地方年鉴。",
        ["青岚社有什么资料？", "文中如何记述青岚社？"],
        as_of="2026-12-29",
    )
    assert b["reason"] in {"REVIEW_CONFLICT", "REVIEW_INCOMPLETE_QUERY", "UNCHANGED"}
    assert not b["write"] and not b["publish"]


def test_even_sufficient_support_is_not_approval():
    proposal = {
        "id": "edit",
        "rankable": True,
        "wp13": True,
        "gate": "PASS",
        "restored": True,
        "qualification": {"publish": False},
        "text": "原句。",
    }
    b = {
        "question": "问题",
        "complete_proof": True,
        "status": "complete",
        "minimal_evidence": [(0, 3)],
    }
    assert (
        review_reason("原句。", ["问题"], proposal, [b]) == "REVIEW_SCOPE_AND_AUTHORITY"
    )
    assert review_reason("原句。", ["问题"], proposal, []) == "MISSING_QUERY_PROOF"
    assert (
        review_reason("原句。", ["问题"], dict(proposal, text="新句。"), [b])
        == "REVIEW_EVIDENCE_MOVED_OR_LOST"
    )
    assert (
        review_reason("原句。", ["问题"], dict(proposal, wp13=False), [b])
        == "INELIGIBLE"
    )


def test_legacy_row_without_inverse_evidence_fails_closed():
    item = {
        "id": "legacy",
        "rankable": True,
        "wp13": True,
        "gate": "PASS",
        "qualification": {"publish": False},
    }
    assert review_reason("正文", [], item, []) == "INCONSISTENT_PREVIEW"
