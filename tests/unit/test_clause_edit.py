import json

import pytest

from geo.build_strategy import fingerprint
from geo.build_verify.clause_edit import assemble, instruction, locate
from scripts.autonomous_clause223 import decode, evaluate

SLOT = "设备控制器能够对配置文件进行检查"
PARAGRAPH = "试用期间，" + SLOT + "，如果检查失败则禁止启动。"
NEW = "设备控制器可以检查配置文件"


def test_rebuild_only_one_source_span():
    span = locate(PARAGRAPH)
    assert PARAGRAPH[slice(*span)] == SLOT
    prompt = instruction(SLOT)
    assert "试用期间" not in prompt and "禁止启动" not in prompt
    assert assemble(PARAGRAPH, span, NEW) == ("STAGED", PARAGRAPH.replace(SLOT, NEW))
    with pytest.raises(ValueError, match="binding"):
        assemble(PARAGRAPH, (1, 4), NEW)


@pytest.mark.parametrize(
    "text",
    [
        "如果发生故障应立即离开测试场地。",
        "甲方、乙方、丙方共同承担管理责任。",
        "（示例，设备控制器能够对配置文件进行检查，附注）。",
        "设备控制器能够对[配置文件]进行检查。",
        "控制器禁止在降雨天气露天使用。",
    ],
)
def test_decline_fragile_spans(text):
    assert locate(text) is None


@pytest.mark.parametrize(
    "replacement",
    [
        NEW + "。",
        "设备控制器不能检查配置文件",
        "控制器检查",
        "设备控制器检查三份配置文件",
        "控制器检查配置文件，设备开机",
        "控制器检查8个配置文件",
        None,
    ],
)
def test_bad_replacements_cannot_stage(replacement):
    assert assemble(PARAGRAPH, locate(PARAGRAPH), replacement)[1] is None


def test_protected_identifier_and_number():
    text = "设备采用型号ABC的控制器进行检查"
    assert assemble(text, locate(text), text.replace("ABC", "ABD"))[1] is None
    text = "设备采用三个独立传感器进行监测"
    assert assemble(text, locate(text), text.replace("三", "二"))[0] == "NUMBER_CHANGED"


def test_response_fields_are_closed():
    assert decode('{"replacement":"x","replacement":"y"}') is None
    assert decode('{"replacement":"x","note":0}') is None
    assert decode("[]") is None
    assert decode('{"replacement":"x"}') == "x"


def test_reconstructed_full_paragraph_has_no_write_authority():
    doc = "前言。\n\n" + PARAGRAPH + "\n\n后记。"
    a = doc.index(PARAGRAPH)
    item = {
        "span": [a, a + len(PARAGRAPH)],
        "clause": locate(PARAGRAPH),
        "source": fingerprint(doc),
        "question": "控制器检查什么？",
    }
    raw = json.dumps({"replacement": NEW})
    result = evaluate(doc, item, raw, None)
    assert result["replacement_paragraph"] == PARAGRAPH.replace(SLOT, NEW)
    assert result["status"] in {"REVIEW_REQUIRED", "BLOCKED"}
    assert not result["adjudication"]["authorized_for_save"]
    with pytest.raises(ValueError, match="Document changed"):
        evaluate(doc + "其他", item, raw, None)


@pytest.mark.parametrize(
    "before,after",
    [
        ("由一個支架承托", "由三個支架承托"),
        ("由一個支架承托", "由支架承托"),
        ("先用两台设备再用三台", "先用三台设备再用两台"),
        ("准备三套材料", "准备三件材料"),
        ("有效期三个月", "有效期三个"),
        ("保留兩張表格", "保留兩張表格和一箱货物"),
    ],
)
def test_free_rewrite_cannot_discard_or_rebind_han_counts(before, after):
    from geo.build_verify.semantic_edit import fresh_prose

    result = fresh_prose(before, after, after, 0, len(before), independent_nli=object())
    assert result["status"] == "BLOCKED"
    assert "CHINESE_COUNT_OR_CLASSIFIER_CHANGED" in result["guard_findings"]


def test_count_guard_does_not_treat_every_han_numeral_as_a_quantity():
    from geo.build_verify.semantic_edit import fresh_prose

    before = "一方面有两个备用支架"
    after = "有两个备用支架"
    result = fresh_prose(before, after, after, 0, len(before))
    assert "CHINESE_COUNT_OR_CLASSIFIER_CHANGED" not in result["guard_findings"]
