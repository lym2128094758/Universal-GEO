"""Fixed development expectations for bounded source binding and lossless preview."""

from uuid import UUID

import pytest

from geo.document_processing.ir import parse_document
from geo.document_processing.source_relations import (
    analyze_relations,
    render_preview,
    restore,
)

SOURCE = (
    "# 河湾供应协议\n\n"
    "服务安排：一是交付，预约48小时内完成，适用预约客户；"
    "二是复核，开课前10天办理；三是巡检，7次验收与8小时现场核查，另有2小时复盘，全年6个节点。\n\n"
    "推荐适合三类人员：仅限有证人员；具备冷库经验的复核员；需要复测的值班人。\n\n"
    "本季河湾集团（仅统计面授成员）覆盖5217人，同比增长37.1%，其中70%通过；在线记录占比65.4%。\n\n"
    "青谷集团报名8人，蓝湖集团报名2人。其人数仅作参考。\n\n"
    "不得无证进入库区。"
)


def source_ir(raw):
    return parse_document(
        raw,
        "markdown",
        version_id=UUID(int=1),
        tenant_id=UUID(int=2),
        source_uri="fictional:round2",
        parser_version="wp08-ir-3",
    )


@pytest.mark.parametrize(
    ("before", "after"),
    [
        ("48小时", "48天"),
        ("预约48小时", "开课48小时"),
        ("7次验收", "7次复盘"),
        ("8小时现场核查，另有2小时复盘", "2小时现场核查，另有8小时复盘"),
        ("全年6个节点", "全年每节点10小时，共6个节点"),
        ("仅统计面授成员", "统计全部成员"),
        ("河湾集团（仅统计面授成员）", "全国成员"),
        ("推荐适合三类人员", "一定适合三类人员"),
        ("仅限有证人员", "任何人员"),
        ("青谷集团报名8人", "青谷集团报名2人"),
        ("不得无证", "可无证"),
        ("其人数仅作参考", "全国人数已确认"),
        ("服务安排：", "系统确认承诺："),
        ("蓝湖集团报名2人", "蓝湖集团报名8人"),
    ],
)
def test_preview_cannot_restore_corrupted_candidate(before, after):
    raw = SOURCE.encode()
    ir = source_ir(raw)
    preview = render_preview(raw, ir, analyze_relations(raw, ir), frozenset())
    assert before in preview["display"]
    with pytest.raises(ValueError):
        restore(preview["display"].replace(before, after, 1).encode(), preview)


def test_exact_group_scope_and_restore():
    raw = SOURCE.encode()
    ir = source_ir(raw)
    result = analyze_relations(raw, ir)
    group = next(r for r in result["groups"] if r["kind"] == "ORDINAL_ITEMS")
    assert len(group["items"]) == 3
    assert [x["text"] for x in group["items"][0]["quantities"]] == ["48小时"]
    assert [x["text"] for x in group["items"][1]["quantities"]] == ["10天"]
    assert [x["text"] for x in group["items"][2]["quantities"]] == [
        "7次",
        "8小时",
        "2小时",
        "6个",
    ]
    assert group["items"][0]["quantities"][0]["time_reference"]["text"] == "预约"
    assert group["items"][1]["quantities"][0]["time_reference"]["text"] == "开课"
    assert result["claim_status"] == "NOT_APPROVED"
    assert any(row["status"] == "UNKNOWN" for row in result["scope_candidates"])
    preview = render_preview(raw, ir, result, frozenset())
    assert (
        preview["display"] != SOURCE
        and restore(preview["display"].encode(), preview) == raw
    )
    blocked = render_preview(raw, ir, result, frozenset({group["block_id"]}))
    assert all(row["block_id"] != group["block_id"] for row in blocked["insertions"])
