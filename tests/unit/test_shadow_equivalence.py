from geo.verification.shadow_equivalence import assess_pair


def test_explicit_unit_and_chinese_counts():
    assert assess_pair("货架有三台", "货架有3台").shadow == "MATCH"
    assert assess_pair("铜块重量2千克", "铜块重量2000克").shadow == "MATCH"


def test_subject_negation_period_and_time_do_not_cancel():
    for before, after in (
        ("甲柜有3台", "乙柜有3台"),
        ("活动仅限会员", "活动不限会员"),
        ("每月收费120元", "每年收费120元"),
        ("自2026年4月8日起", "截至2026-04-08"),
    ):
        result = assess_pair(before, after)
        assert result.shadow != "MATCH" and result.review


def test_cross_paragraph_or_unbound_pronoun_requires_review():
    result = assess_pair(
        "它每月收费120元。\n另一选项待定。", "它按月收费120元。\n另一选项待定。"
    )
    assert result.shadow == "REVIEW" and result.review and result.nli == "NOT_RUN"
