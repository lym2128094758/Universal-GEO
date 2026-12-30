"""Frozen v1 reproductions and post-audit split controls without outcome labels."""

from dataclasses import replace

import pytest

from geo.application.unified_competition import Context, compile_candidate
from geo.experiments.geo006_eligibility import eligibility
from geo.experiments.geo006_guard import RULE, guarded

Q = ("青枫公园位于哪里？", "松江学院开设什么专业？")
PARK = "青枫公园位于中山北路。"
CITY = "古城公园位于东海路。"
SCHOOL = "松江学院是一所铁路工程学校。"


def bound(before, after, run=PARK):
    c = Context(before + run + after, Q)
    x = compile_candidate(
        c,
        "FOCUS",
        before + ("\n\n" if before else "") + run + ("\n\n" if after else "") + after,
    )
    return c, x


@pytest.mark.parametrize(
    "lead,next_clause,reason",
    [
        ("", "青枫公园坐落在海滨。", "REPEATED_SUBJECT"),
        ("甲" * 247 + "。", "开放只针对持证居民。", "QUALIFICATION_IN_PARAGRAPH"),
    ],
)
def test_independent_audit_regressions(lead, next_clause, reason):
    c, x = bound(lead, next_clause + CITY + SCHOOL)
    assert eligibility(c, x)["eligible"]
    result = guarded(c, x)
    assert not result["eligible"] and result["reason"] == reason and not result["proof"]


@pytest.mark.parametrize(
    "before,after",
    [
        ("青枫公园坐落在海滨。", CITY + SCHOOL),
        ("", "青枫\u200b公园坐落在海滨。" + CITY + SCHOOL),
        ("", CITY + "开放对象为持证居民。" + SCHOOL),
        ("", CITY + "开放只针对持证居民。" + SCHOOL),
        ("开放只针对持证居民。", CITY + SCHOOL),
        ("该公园位于中山路。", CITY + SCHOOL),
        ("附近公园位于中山路。", CITY + SCHOOL),
        ("", "没带证明也不能入园。" + CITY + SCHOOL),
        ("", "对外服务面向本地居民。" + CITY + SCHOOL),
        ("", "凭居民证开放。" + CITY + SCHOOL),
        ("", "这座公园位于中山路。" + CITY + SCHOOL),
        ("", "青枫公园北园位于西城。" + CITY + SCHOOL),
        ("", CITY + "青 枫 公 园坐落在海滨。" + SCHOOL),
    ],
)
def test_repeated_or_scope_unresolved(before, after):
    c, x = bound(before, after)
    assert not guarded(c, x)["eligible"]


@pytest.mark.parametrize(
    "before,after",
    [
        ("", CITY + SCHOOL),
        (CITY + "清水公园位于丽水北路。", "南城大学位于青城大道。" + SCHOOL),
        (CITY + SCHOOL, ""),
    ],
)
def test_distinct_independent_neighbors(before, after):
    c, x = bound(before, after)
    result = guarded(c, x)
    assert result["eligible"] and result["proof"]["seam_rule"] == RULE
    assert result["proof"]["independent_neighbors"] == bool(before) + bool(after)
    assert x.verification_status == "HARD_BLOCKED"


def test_never_promote_or_reuse_invalid_inputs():
    c, x = bound("", CITY + SCHOOL)
    for ctx, y in [
        (replace(c, permitted=False), x),
        (replace(c, frozen=((1, 2),)), x),
        (replace(c, chars=1), x),
        (c, x.model_copy(update={"score": 500})),
        (c, x.model_copy(update={"candidate_id": "forged"})),
        (c, compile_candidate(c, "NO_OP", c.source)),
    ]:
        assert not eligibility(ctx, y)["eligible"]
        assert guarded(ctx, y) == eligibility(ctx, y)
    assert not guarded(c, x, as_of="2027-01-01")["eligible"]


def test_short_double_seam_cannot_override_parent_budget():
    c, x = bound(CITY, SCHOOL)
    assert "EDIT_BUDGET" in x.preconditions
    assert guarded(c, x) == eligibility(c, x)
    assert not guarded(c, x)["eligible"]


@pytest.mark.parametrize(
    "correction",
    [
        "前两句均有误。",
        "这一说法后来被推翻。",
        "请以最新地址为准。",
        "曾有另一种说法。",
        "两者互换。",
        "前述内容已失效。",
    ],
)
def test_delayed_correction_behind_independent_neighbor(correction):
    c, x = bound("甲" * 240 + "。秋叶公园位于南部大道。", CITY + correction + SCHOOL)
    if correction in ("前两句均有误。", "请以最新地址为准。", "曾有另一种说法。"):
        assert eligibility(c, x)["eligible"]
    else:
        assert not eligibility(c, x)["eligible"]
    assert not guarded(c, x)["eligible"]


def test_remote_unbound_sentence_rejected_even_with_unambiguous_neighbors():
    c, x = bound(
        "秋叶公园位于南部大道。",
        CITY + "园内另有说明。" + SCHOOL + "南城大学位于青城大道。",
    )
    assert eligibility(c, x)["eligible"]
    assert guarded(c, x)["reason"] == "DOCUMENT_SCOPE_UNPROVEN"
