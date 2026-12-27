from geo.generation.source_qa import local_location_qa
from scripts.autonomous_grounded_edits171 import assess_move


def test_extractive_qa_wraps_one_exact_source_and_keeps_patch_reversible():
    query = "北岸办事处在哪里？"
    answer = "北岸办事处位于综合服务楼。"
    text = "# 办事指南\r\n\r\n本文介绍办理地点。\r\n\r\n" + answer
    result = local_location_qa(text, "markdown", query)
    assert result["status"] == "PASS"
    assert not result["production_write"]
    assert result["candidate"].count(answer) == 1
    assert result["candidate"].endswith(f"问：{query}\r\n答：{answer}")
    patch = result["patch"]
    a = patch["start"]
    replacement_end = a + len(patch["after"])
    assert (
        result["candidate"][:a]
        + patch["before"]
        + result["candidate"][replacement_end:]
        == text
    )


def test_extractive_qa_preserves_authority_context_and_requires_independent_grounding():
    query = "北岸办事处在哪里？"
    answer = "北岸办事处位于综合服务楼。"
    text = "本文介绍办理地点。\n\n" + answer
    freeze = [(len(text) - len(answer), len(text))]
    assert local_location_qa(text, "markdown", query, frozen=freeze)["status"] == (
        "CONTEXT_RESTRICTION_OR_FROZEN"
    )
    changed = text + "\n\n北岸办事处计划迁至南岸。"
    assert local_location_qa(changed, "markdown", query)["status"] == (
        "CONTEXT_RESTRICTION_OR_FROZEN"
    )
    scoped = text + "\n\n该场所仅供现场咨询。"
    assert local_location_qa(scoped, "markdown", query)["status"] == (
        "CONTEXT_RESTRICTION_OR_FROZEN"
    )
    ambiguous = text + "\n\n北岸办事处位于另外一栋楼。"
    assert local_location_qa(ambiguous, "markdown", query)["status"] == (
        "NO_UNIQUE_STANDALONE_SOURCE_ANSWER"
    )
    wrong_scope = "# 行政区\n\n北岸办事处位于南岸县。"
    result = local_location_qa(wrong_scope, "markdown", query)
    assert result["status"] == "REVIEW_REQUIRED"
    assert "QUERY_ANSWER_SCOPE_UNPROVEN" in result["findings"]


def test_existing_conclusion_roundtrips_but_remains_under_independent_review():
    conclusion = "结论：河湾园区提供现场访客登记服务。"
    text = (
        "# 河湾园区办理指南\n\n"
        "河湾园区汇总了访客办理相关的服务资料。园区设施的位置、用途和开放说明分别在本页记录。"
        "访客可以在进场前查看资料，了解场地环境和办事事项。\n\n"
        "园区现场维护小组负责搜集设施信息，并定期整理服务记录。"
        "工作人员按照设施类型整理资料来源，现场服务与线上咨询的说明分别采用不同格式。\n\n"
        "园区页面由运营同事持续更新，服务流程对应的办件材料另存于目录。"
        "参观设施、访客线路与园区介绍的每个栏目都有独立记录，便于日常查看。\n\n"
        f"{conclusion}\n\n"
        "下文保留办理记录与服务更新。"
    )
    assert assess_move(text) == "REVIEW_REQUIRED"
    start = text.index(conclusion)
    assert assess_move(text, ((start, start + len(conclusion)),)) == "FROZEN_RANGE"
