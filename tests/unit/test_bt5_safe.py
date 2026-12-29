from geo.studio.bt5_safety import ablate, assess, local_preview, preview_grant


def test_assess_has_five_independent_dimensions_and_no_authority():
    result = assess(
        "甲产品当前价格为100元。乙产品历史价格为80元。",
        "甲产品当前价格为100元。\n\n乙产品历史价格为80元。",
    )
    assert result["state"] == "AUTO_PASS"
    assert set(result["dimensions"]) == {
        "generation",
        "technical",
        "fact",
        "user_operation",
        "delivery",
    }
    assert result["authorized_for_save"] is False and result["publish"] is False
    assert result["scope"]["unrelated"]


def test_unrelated_historical_risk_does_not_veto_independent_layout():
    source = "甲产品当前价格为100元。乙产品历史价格为80元。"
    candidate = "甲产品当前价格为100元。\n\n乙产品历史价格为80元。"
    result = assess(source, candidate)
    assert (
        "UNRELATED_GLOBAL_RISK_IGNORED" in result["reasons"]
        or result["state"] == "AUTO_PASS"
    )
    assert not result["scope"]["local"] and not result["scope"]["dependent"]


def test_local_retraction_is_not_ignored():
    result = assess(
        "甲产品当前价格为100元。甲产品价格已撤销。", "甲产品当前价格为100元。"
    )
    assert result["state"] in {"HARD_BLOCK", "REVIEW_REQUIRED"}
    assert result["scope"]["local"] or result["scope"]["dependent"]


def test_revocation_is_hard_and_never_authorized():
    result = assess("甲馆位于长沙。", "甲馆位于长沙。", revoked=True)
    assert result["state"] == "HARD_BLOCK"
    assert result["dimensions"]["delivery"] == "DELIVERY_FORBIDDEN"
    assert not result["authorized_for_save"]


def test_ablation_isolated_and_does_not_change_assess():
    source = "甲馆位于长沙。乙馆位于苏州。"
    candidate = "甲馆位于长沙。\n\n乙馆位于苏州。"
    before = assess(source, candidate)
    shadow = ablate(source, candidate)
    after = assess(source, candidate)
    assert before["state"] == after["state"]
    assert set(shadow["gates"]) >= {
        "operation_proof",
        "wp13",
        "whole_article",
        "global_risk",
        "local_risk",
    }


def test_scope_subject_swap_is_not_auto_pass():
    result = assess("甲馆位于长沙。乙馆位于苏州。", "甲馆位于苏州。乙馆位于长沙。")
    assert result["state"] != "AUTO_PASS"


def test_table_note_and_manual_append_require_review_or_block():
    source = "甲机型功率为500W。注：仅会员可用。"
    result = assess(source, "甲机型功率为500W。")
    assert result["state"] in {"HARD_BLOCK", "REVIEW_REQUIRED"}
    result = assess("甲馆位于长沙。", "甲馆位于长沙。保证永久有效。")
    assert result["state"] != "AUTO_PASS"


def test_explicit_local_preview_recovers_exact_excerpt_without_delivery_authority():
    source = "甲馆位于长沙。乙馆历史地址在苏州。"
    result = local_preview(
        source,
        "甲馆位于长沙。",
        [(0, 7)],
        grant=preview_grant(source, [(0, 7)], authorized=True),
    )
    assert result["state"] == "REVIEW_REQUIRED" and result["scope_authorized"]
    assert (
        result["scope_proof"] == "EXACT_SOURCE_SPANS"
        and result["dimensions"]["technical"] == "LOCAL_PROOF_REVIEW"
    )
    assert result["authorized_for_save"] is False and result["publish"] is False


def test_forged_or_partial_scope_cannot_pass():
    source = "甲馆位于长沙。乙馆历史地址在苏州。"
    for spans in [[(0, 6)], [(0, 7), (6, 8)], [(0, 99)], []]:
        result = local_preview(
            source,
            "甲馆位于长沙。",
            spans,
            grant=preview_grant(source, [(0, 7)], authorized=True),
        )
        assert not result["scope_authorized"] and result["state"] != "AUTO_PASS"


def test_local_preview_rejects_cross_sentence_retraction_and_unknown_antecedent():
    for tail in ("甲馆已撤销。", "该馆已撤销。", "该馆值得参观。"):
        result = local_preview(
            "甲馆位于长沙。" + tail,
            "甲馆位于长沙。",
            [(0, 7)],
            grant=preview_grant("甲馆位于长沙。" + tail, [(0, 7)], authorized=True),
        )
        assert result["state"] in {"HARD_BLOCK", "REVIEW_REQUIRED"}
        assert "LOCAL_PREVIEW_PROVED" not in result["reasons"]


def test_untrusted_implicit_local_scope_remains_whole_article_gate():
    source = "甲馆位于长沙。乙馆历史地址在苏州。"
    result = assess(source, "甲馆位于长沙。")
    assert result["state"] == "HARD_BLOCK" and not result["scope_authorized"]


def test_bound_to_exact_input_and_preapproved_scope():
    import pytest

    s = "衡州馆位于北苑。明州馆历史地址在西街。"
    part = s.split("。")[0] + "。"
    rs = [(0, len(part))]
    g = preview_grant(s, rs, authorized=True)
    for t in (s + "昨日该消息已被撤销。", s.replace("明州", "南州")):
        assert local_preview(t, part, rs, grant=g)["state"] == "HARD_BLOCK"
    assert not local_preview(s, part, rs, grant={"authorized": True})[
        "scope_authorized"
    ]
    assert not local_preview(s, part, rs, revoked=True, grant=g)["scope_authorized"]
    assert not local_preview(s, part, rs)["scope_authorized"]
    assert not local_preview(s, part, rs, ["明州馆在哪？"], grant=g)["scope_authorized"]
    with pytest.raises(PermissionError):
        preview_grant(s, rs)
    for bad in [
        [(-1, 1)],
        [(0, 1)],
        [(0, len(s) + 1)],
        [(False, len(part))],
        [(0, len(part)), (0, len(part))],
        ["bad"],
    ]:
        with pytest.raises(PermissionError):
            preview_grant(s, bad, authorized=True)


def test_long_distance_note_no_local_proof():
    t = "中林馆位于南岸。"
    for n in (1, 2, 3, 5, 10, 20):
        s = t + "西泽店位于北岸。" * n + "此前该馆位置记录已撤销。"
        rs = [(0, len(t))]
        g = preview_grant(s, rs, authorized=True)
        z = local_preview(s, t, rs, grant=g)
        assert not z["reviewable"] and z["state"] == "HARD_BLOCK"


def test_technical_grant_cannot_approve_or_mutate_a_document():
    s = "西园馆位于北郊。东园馆位于市区。"
    t = s.split("。")[0] + "。"
    rs = [(0, len(t))]
    g = preview_grant(s, rs, authorized=True)
    z = local_preview(s, t, rs, grant=g)
    assert z["reviewable"] and z["original_route"]["state"] == "HARD_BLOCK"
    assert z["dimensions"]["delivery"] == "DELIVERY_FORBIDDEN"
    assert not z["authorized_for_save"] and not z["publish"]
    assert not local_preview(s, t.replace("北郊", "东郊"), rs, grant=g)["reviewable"]


def test_delta_categories_are_not_entailment():
    duplicated = "课程仅限会员参加。"
    assert "repaired_duplicate" in {
        x["category"] for x in assess(duplicated * 2, duplicated)["risk_delta"]
    }
    assert "expanded" in {
        x["category"] for x in assess(duplicated, duplicated * 2)["risk_delta"]
    }
    assert "introduced" in {
        x["category"]
        for x in assess("海边有风。", "海边有风。承诺免单。")["risk_delta"]
    }
    assert "unresolved" in {
        x["category"] for x in assess(duplicated, "课程开放。")["risk_delta"]
    }
