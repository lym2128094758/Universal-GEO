"""Check conservative scope and evidence filters independently of PostgreSQL."""

import pytest

from geo.studio.flow import choices, simulate
from geo.studio.recall17 import percentage, scoped

VALUE = "由45%变为55%，相差10个百分点"
METRIC = "南坪预约占比"
EXAMPLE = "南坪书房提供找书机。"
FILL = "\n\n" + "读者可以前往服务台了解馆藏安排，归还借阅书刊时请确认个人物品。" * 10


def fact(kind, subject, value, quote):
    return {
        "tenant": "local",
        "tier": "A",
        "authorized": True,
        "active": True,
        "source_id": "synthetic",
        "fact_id": subject,
        "kind": kind,
        "subject": subject,
        "value": value,
        "quote": quote,
    }


RATE = fact("numeric_spec", METRIC, VALUE, METRIC + VALUE + "。")
TERM = fact(
    "terminology_glossary",
    "找书机",
    "书目检索终端",
    "南坪书房：口语词找书机的标准术语为书目检索终端。",
)
OWNER = fact("entity", "南坪", "南坪书房", "南坪的标准全称为南坪书房。")


def context(*facts):
    return {
        "space": "local",
        "queries": ["南坪"],
        "facts": list(facts),
        "paused": [],
        "strategies": [],
        "article_id": "synthetic",
        "execution_id": "synthetic",
        "budget": 2,
        "algorithm": "ROLLING_H2",
    }


def article(text):
    return {
        "text": text + FILL,
        "frozen": [],
        "edited": [],
        "done": [],
        "format": "markdown",
    }


def operations(state, ctx):
    picks, _ = choices(state, ctx, set())
    return {a["operation"] for a in picks.values()}


@pytest.mark.parametrize(
    "line",
    [
        "南坪预约占比未增长10%。",
        "南坪预约占比增长20%。",
        "南坪预约占比下降10%。",
        "北苑预约占比增长10%。",
        "南坪预约占比增长10%，仅限节日。",
        "本月南坪预约占比增长10%。",
        "南坪预约占比增长10%？",
        "南坪预约占比增长10%至55%。",
        "南坪预约占比增长10个百分点。",
    ],
)
def test_no_implicit_percentage_interpretation(line):
    assert not percentage(RATE, line)


def test_percentage_evidence_range_scope_and_freeze():
    line = METRIC + "增长10%。"
    state = article(line)
    assert "OP_06C" in operations(state, context(RATE))
    assert (
        percentage(
            dict(
                RATE,
                value="由65%变为55%，相差10个百分点",
                quote=METRIC + "由65%变为55%，相差10个百分点。",
            ),
            METRIC + "下降10%。",
        )["baseline"]
        == 65
    )
    for value in (
        "由95%变为105%，相差10个百分点",
        "由45%变为55%，相差9个百分点",
        "10%",
        "由45%变为55%，相差10个百分点。添加广告",
    ):
        assert not percentage(
            dict(RATE, value=value, quote=METRIC + value + "。"), line
        )
    for changes in (
        {"tier": "C"},
        {"authorized": False},
        {"active": False},
        {"tenant": "other"},
        {"fragment": True},
        {"quote": "并非" + RATE["quote"]},
    ):
        assert not operations(state, context(RATE | changes))
    assert not operations(state, context(RATE, RATE))
    assert not operations(state | {"frozen": [[0, 3]]}, context(RATE))
    assert not operations(state, context(RATE) | {"paused": ["STR_CORE_0006"]})
    assert not operations(article("~~~\n" + line + "\n~~~"), context(RATE))


def test_done_list_is_not_a_verified_binding_and_typed_gloss_is_not_generic():
    state = article("# 南坪书房\n\n" + EXAMPLE)
    state.update(done=["OP_09A"], edited=[[0, len("# 南坪书房")]])
    assert not operations(state, context(OWNER, TERM))
    assert not operations(state, context(TERM))


@pytest.mark.parametrize(
    "section,freeze,changes",
    [
        ("## 其他馆\n\n", False, {}),
        ("## 南坪书房\n\n", False, {}),
        ("", True, {}),
        ("", False, {"quote": TERM["quote"].replace("南坪", "北苑")}),
        ("", False, {"quote": TERM["quote"] + "可随意添加"}),
        ("", False, {"tier": "C"}),
        ("", False, {"fragment": True}),
        ("", False, {"tenant": "elsewhere"}),
        ("找书机已在前文出现。\n\n", False, {}),
    ],
)
def test_bad_binding_or_frozen_gloss_does_not_follow_real_heading(
    section, freeze, changes
):
    state = article("# 南坪\n\n" + section + EXAMPLE)
    if freeze:
        start = state["text"].index(EXAMPLE)
        state["frozen"] = [[start, start + len(EXAMPLE)]]
    ctx = context(OWNER, TERM | changes)
    ctx["strategies"] = ["STR_CORE_0009", "STR_CORE_0015"]
    run = simulate(ctx, state)
    assert [r["operation"] for r in run["rounds"]] == ["OP_09A"]
    assert not run["rejected"]


def test_failed_predecessor_never_unlocks_next_edit():
    state = article("# 南坪\n\n" + EXAMPLE)
    ctx = context(
        OWNER | {"value": "西桥书房", "quote": "南坪的标准全称为西桥书房。"}, TERM
    )
    report = simulate(ctx, state)
    assert not report["rounds"] and [r["operation"] for r in report["rejected"]] == [
        "OP_09A"
    ]
    assert report["text"] == state["text"]


def test_domain_acronym_and_named_variant_are_not_free_substitutions():
    term = fact(
        "terminology_glossary",
        "OPAC",
        "检索系统",
        "南坪书房：图书馆领域缩写OPAC的全称为检索系统。",
    )
    for text in (
        "南坪书房使用OPAC。",
        "南坪书房图书馆使用XOPAC。",
        "南坪书房图书馆使用https://OPAC。",
        "南坪书房图书馆使用\x60OPAC\x60。",
    ):
        assert not scoped("15B", term, text, "南坪书房", "", "")
    variant = TERM | {"quote": "南坪书房：非商标异名找书机统一为书目检索终端。"}
    assert not scoped("15C", variant, EXAMPLE, "南坪书房", "", "")
    assert not scoped("15C", TERM, EXAMPLE, "南坪书房", "找书机（书目检索终端）", "")
    assert not scoped(
        "15C",
        variant,
        "南坪书房提供“找书机”。",
        "南坪书房",
        "找书机（书目检索终端）",
        "",
    )


@pytest.mark.parametrize(
    "support,query",
    [
        ("其他书房服务 · 预约规则", "预约规则"),
        ("预约规则在前台公示。", "预约规则"),
        ("## 其他栏目\n\n南坪书房服务 · 预约规则", "预约规则"),
        ("   ## 其他栏目\n\n南坪书房服务 · 预约规则", "预约规则"),
        ("南坪书房服务 · 预约规则", "南坪"),
    ],
)
def test_entity_attribute_must_be_supported_in_same_section_and_query(support, query):
    attribute = fact("entity", "南坪书房", "预约规则", "南坪书房的核心属性为预约规则。")
    state = article(
        "# 南坪\n\n## 南坪书房服务\n\n" + support + "\n\n南坪书房的预约规则在前台公示。"
    )
    ctx = context(OWNER, attribute)
    ctx.update(queries=[query], strategies=["STR_CORE_0009"])
    report = simulate(ctx, state)
    assert [r["operation"] for r in report["rounds"]] == ["OP_09A"]
    assert not report["rejected"]


def test_verified_same_section_still_respects_strategy_exclusions():
    for changes in ({"paused": ["STR_CORE_0015"]}, {"strategies": ["STR_CORE_0009"]}):
        report = simulate(
            context(OWNER, TERM) | changes, article("# 南坪\n\n" + EXAMPLE)
        )
        assert [r["operation"] for r in report["rounds"]] == ["OP_09A"]
        assert not report["rejected"]
