import pytest

from geo.studio.bt4_semantics import analyze
from geo.studio.bt5_compiler import compile_instruction
from geo.studio.bt5_edits import MECHANISMS, apply_mechanism, generate_edits
from geo.studio.bt5_web import parse_response, review_candidate, review_items


def test_compiler_is_specific_and_separates_modes():
    source = "甲馆位于长沙。乙馆开放三天。"
    plan = compile_instruction(source, ["甲馆位于哪里？"], selection="single", budget=2)
    assert plan["version"].startswith("BT005-")
    assert plan["source_hash"]
    assert plan["web_prompt"] and source in plan["web_prompt"]
    assert plan["approval"] == {
        "authorized_for_save": False,
        "publish": False,
        "requires_human_review": True,
    }
    assert plan["operations"]
    restricted = compile_instruction(source, mode="authorized", external_evidence=[])
    assert "不能增加外部事实" in restricted["web_prompt"]


@pytest.mark.parametrize("selection", ["auto", "single", "multi", "full"])
def test_selection_contract(selection):
    out = compile_instruction(
        "甲馆位于长沙。", strategies=["STR_CORE_0001"], selection=selection, budget=2
    )
    assert out["strategies"]
    assert all(x["strategy_id"] == "STR_CORE_0001" for x in out["strategies"])


def test_edit_rows_have_no_delivery_authority_and_no_fallback_answer():
    rows = generate_edits("甲馆位于长沙。", ["乙馆位于哪里？"])
    assert rows[0]["mechanism"] == "noop"
    assert all(not r["publish"] and not r["authorized_for_save"] for r in rows)
    assert not any(r["mechanism"] == "direct_answer" and r["eligible"] for r in rows)


def test_web_parser_rejects_extra_fields_and_duplicate_keys():
    with pytest.raises(ValueError):
        parse_response('{"text":"x","extra":1}')
    with pytest.raises(ValueError):
        parse_response('{"text":"x","text":"y"}')
    assert parse_response("```text\n安全正文。\n```")["text"] == "安全正文。"


def test_review_acceptance_is_separate_from_save_and_publish():
    source = "甲馆位于长沙。"
    result = review_candidate(source, "甲馆位于长沙。", decision="accept")
    assert result["decision"] == "accept"
    assert (
        result["approved"] is False
        and result["save"] is False
        and result["publish"] is False
    )
    partial = review_items(
        source,
        source,
        [
            {
                "id": "p1",
                "source_span": [0, 7],
                "candidate_span": [0, 7],
                "decision": "accept",
            }
        ],
        ["甲馆位于哪里？"],
    )
    assert partial["items"][0]["accepted"] is False
    assert partial["approved"] is False and partial["save"] is False


def test_bt5_binding_evidence_is_advisory_and_source_bound():
    source = "甲馆位于长沙。"
    analysis = {
        "bindings": [
            {
                "question": "甲馆位于哪里？",
                "bt5": {
                    "subject": ["甲馆"],
                    "target_relation": "location",
                    "answer": "长沙",
                    "grade": "QE2",
                    "evidence": [[0, 7]],
                },
            }
        ]
    }
    plan = compile_instruction(
        source, ["甲馆位于哪里？"], analysis=analysis, selection="single"
    )
    assert plan["query_evidence"][0]["evidence"][0]["text"] == source
    assert plan["query_evidence"][0]["advisory"] is True
    tampered = dict(analysis)
    tampered["bindings"] = [
        {"question": "甲馆位于哪里？", "bt5": {"evidence": [[0, 6]], "answer": "长沙"}}
    ]
    assert (
        compile_instruction(source, ["甲馆位于哪里？"], analysis=tampered)[
            "query_evidence"
        ]
        == []
    )
    native = analyze(source, ["甲馆位于哪里？"])
    native_plan = compile_instruction(
        source,
        ["甲馆位于哪里？"],
        analysis=native,
        strategies=["OP_01A"],
        selection="single",
    )
    assert native_plan["facts"] and native_plan["source_hash"]
    assert native_plan["strategies"][0]["operation_ids"] == [
        "OP_01A",
        "OP_01B",
        "OP_01C",
    ]


def test_all_mechanisms_have_a_strict_entry_point():
    for mechanism in MECHANISMS:
        row = apply_mechanism("甲馆位于长沙。", mechanism, ["甲馆位于哪里？"])
        assert row["mechanism"] == mechanism
        assert row["authorized_for_save"] is False and row["publish"] is False
