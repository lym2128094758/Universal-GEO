"""Offline regressions over fictional documents. No access to article archives."""

import json
from hashlib import sha256

import pytest

from geo.studio.docgraph3 import build_graph


def edges(graph, kind):
    return [e for e in graph["edges"] if e["kind"] == kind]


def test_source_identity_edge_integrity_and_non_authority():
    text = (
        "# 🌲 总览\r\n## 结果\r\n\r\n若签约，银杉集团支持48小时[1]。因此可用于核对。\r\n"
        "### 明细\r\n- 另有12名职员。\r\n- 其中10人参与。\r\n[1]: 资料甲\r\n"
        "~~~py\r\n虚构公司收费1元。\r\n~~~\r\n"
    )
    g = build_graph(text)
    assert json.loads(json.dumps(g)) == build_graph(text)
    assert g["sha256"] == sha256(text.encode()).hexdigest()
    assert g["sections"][2]["parent_id"] == g["sections"][1]["id"]
    assert len(edges(g, "SUBSECTION")) == 2
    assert edges(g, "CAUSE") and edges(g, "NEXT_PARAGRAPH")
    assert all("虚构公司" not in p["text"] for p in g["paragraphs"])
    assert g["authorization"] == "UNKNOWN"
    assert all(
        c["authorization"] == "UNKNOWN" and c["verification"] == "NOT_RUN"
        for c in g["claims"]
    )
    ids = set()
    for key, count in g["counts"].items():
        assert count == len(g[key])
        if key == "edges":
            continue
        for node in g[key]:
            assert text[node["start"] : node["end"]] == node["text"]
            assert node["id"] not in ids
            ids.add(node["id"])
            for q in node.get("quantities", []):
                assert text[q["start"] : q["end"]] == q["text"]
    assert all(e["source"] in ids and e["target"] in ids for e in g["edges"])


def test_aliases_and_coreference_respect_ambiguity_and_heading_boundaries():
    dictionary = {"蓝湾集团": ["蓝湾", "Blue", "共同"], "青谷公司": ["共同", "青谷"]}
    g = build_graph(
        "# 甲\n共同提供1元。\n蓝湾（共同）提供2元。\n该公司提供3元。\n"
        "蓝湾报名8人，青谷报名2人。\n其人数待核。\n## 乙\n该公司提供12元。",
        dictionary,
    )
    s = g["sentences"]
    assert not s[0]["subjects"] and g["entities"][0]["status"] == "AMBIGUOUS"
    assert s[1]["subjects"] == s[2]["subjects"] == ["蓝湾集团"]
    assert len(edges(g, "COREFERENCE_CANDIDATE")) == 1
    assert s[2]["subject_method"] == "COREFERENCE_CANDIDATE"
    assert [q["subject"] for q in s[3]["quantities"]] == ["蓝湾集团", "青谷公司"]
    assert not s[4]["subjects"] and not s[5]["subjects"]
    assert "UNRESOLVED_COREFERENCE" in g["warnings"]
    assert "AMBIGUOUS_ALIAS" in g["warnings"]


def test_models_literal_aliases_and_distinct_quantities():
    g = build_graph(
        "A+B 的 ZX-850 比 ZX-900 便宜1,500元。\nSUPERBLUE 与 blue。",
        {"甲品牌": ["A+B", "BLUE"]},
    )
    assert [m["canonical"] for m in g["entities"]] == [
        "甲品牌",
        "ZX-850",
        "ZX-900",
        "甲品牌",
    ]
    assert len(edges(g, "COMPARISON")) == 1
    [q] = g["sentences"][0]["quantities"]
    assert q["normalized"] == "1500元" and q["subject"] is None


def test_conditional_and_negative_scope_does_not_cross_clause():
    g = build_graph(
        "2022年至2025年，若为会员，除周末外，不提供1千克，附赠1000克。"
        "价格不超过1.5万元，年增幅为3%，较上期高3个百分点。"
    )
    s, t = g["sentences"]
    assert s["times"] == ["2022年至2025年"]
    assert s["conditions"] == ["若为会员"] and s["exceptions"] == ["除周末外"]
    assert s["negations"] == ["不提供1千克"]
    assert [q["negated"] for q in s["quantities"]] == [True, False]
    assert {q["normalized"] for q in s["quantities"]} == {"1000克"}
    assert t["quantities"][0]["comparator"] == "不超过" and not t["negations"]
    assert [q["normalized"] for q in t["quantities"]] == ["15000元", "3%", "3个百分点"]
    assert len(edges(g, "QUALIFIED_BY")) == 3


def test_table_headers_and_image_captions_do_not_leak_between_rows():
    text = (
        "| 品牌 | 收费 | 备注 |\n| --- | --- | --- |\n"
        "| 甲厂 | 10元 | A\\|B |\n| 乙厂 | 20元 |  |\n\n"
        "![方案](a.png)\n图一：方案示意图\n\n## 其他\n其支持4人。"
    )
    g = build_graph(text, {"甲厂": [], "乙厂": []})
    assert len(edges(g, "COLUMN_HEADER")) == 6
    assert len(edges(g, "ROW_LABEL")) == 4
    assert len(edges(g, "CAPTION_CANDIDATE")) == 1
    assert [c["quantities"][0]["subject"] for c in g["claims"]] == [
        "甲厂",
        "乙厂",
        None,
    ]
    assert all("a.png" not in s["text"] for s in g["sentences"])


def test_references_resolve_by_id_without_guessing_and_keep_distance():
    text = (
        "支持1人[1]。支持2人[2]。支持3人[3]。支持4人。支持5人吗？\n"
        "[1]: 依据一\n[2]: 依据二\n[2]: 第二种来源\n"
    )
    g = build_graph(text)
    assert len(g["claims"]) == 4
    assert [len(c["evidence_ids"]) for c in g["claims"]] == [1, 0, 0, 0]
    assert {"UNRESOLVED_REFERENCE", "AMBIGUOUS_REFERENCE"} <= set(g["warnings"])
    [edge] = edges(g, "CITES")
    assert edge["distance_chars"] == text.index("[1]:") - g["claims"][0]["end"]
    assert all(e["verification"] == "UNKNOWN" for e in g["evidence"])


@pytest.mark.parametrize(
    "glossary", [[], {"甲": "乙"}, {"甲": [None]}, {"": ["甲"]}, {"甲": [" "]}]
)
def test_invalid_alias_dictionary_fails_closed(glossary):
    with pytest.raises(ValueError):
        build_graph("示例", glossary)


def test_do_not_bind_later_subject_or_turn_url_fragments_into_facts():
    g = build_graph(
        "支持3人，蓝湾集团收费9元。\n来源：https://example.test/2023年/ZX-88/12元\n参考[详情](https://example.test/1元)。"
    )
    assert [q["subject"] for q in g["sentences"][0]["quantities"]] == [None, "蓝湾集团"]
    assert all(not s["times"] and not s["quantities"] for s in g["sentences"][1:])
    assert len(g["claims"]) == 1 and not g["claims"][0]["evidence_ids"]
    assert not edges(g, "CITES") and len(edges(g, "ADJACENT_SOURCE_CANDIDATE")) == 1
    assert [m["text"] for m in g["entities"]] == ["蓝湾集团"]


def test_malformed_table_unknown_addresses_do_not_silently_create_facts():
    g = build_graph("| 名称 | 结果 |\n| --- | --- |\n| 甲公司 | 12元 | 额外列 |\n")
    assert "MARKDOWN_CELL_POSITION_UNKNOWN" in g["warnings"]
    assert not g["claims"] and not edges(g, "ROW_LABEL")
