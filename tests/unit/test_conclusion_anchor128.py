from geo.build_strategy import execute, fingerprint
from geo.studio.flow import conclusion_entity_anchor


def test_title_entity_can_anchor_conclusion_that_begins_with_condition():
    head = "# 青石训练场\n\n登记处提供当天说明和完整核对入口。\n\n"
    conclusion = "结论：仅在保存批准记录后，青石训练场提供三次设备核对。"
    article = head + conclusion + "\n\n办理记录在登记处保存。" * 24
    anchor = conclusion_entity_anchor(article, len(head), conclusion)
    assert anchor == "青石训练场"
    context = {
        "text": article,
        "version": fingerprint(article),
        "tenant": "local-test",
        "frozen": [],
        "edited": [],
        "completed": [],
        "query": "青石训练场提供几次设备核对",
        "entity_anchor": anchor,
    }
    assert execute("OP_01A", context)["status"] == "CANDIDATE"
    frozen = context | {"frozen": [[len(head), len(head) + len(conclusion)]]}
    assert execute("OP_01A", frozen)["reason"] == "FROZEN_RANGE"


def test_first_words_do_not_implicitly_bind_unrelated_entity():
    heading = "# 青石训练场\n\n登记处提供当天说明和完整核对入口。\n\n"
    target = "结论：仅在保存批准记录后，其他场所提供三次设备核对。"
    assert conclusion_entity_anchor(heading + target, len(heading), target) == "仅在"
