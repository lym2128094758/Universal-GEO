import pytest

from geo.studio.bt5_compiler import compile_instruction
from geo.studio.bt5_edits import apply_mechanism, verify_operation
from geo.studio.bt5_language import analyze
from geo.studio.bt5_web import change_items, review_items
from scripts.bt5_compiler_audit import CASES, GRANT, QS, SOURCE


@pytest.mark.parametrize("mechanism", list(CASES))
def test_named_operation_is_nonidentical_and_replayable(mechanism):
    source, qs = CASES[mechanism]
    row = apply_mechanism(source, mechanism, qs)
    assert row["id"] != "NO_CANDIDATE" and row["text"] != source
    assert row["restored"] and row["proof"]["operation_proved"]
    assert verify_operation(source, row)
    assert not verify_operation(source, row | {"text": source + "补充。"})
    assert not row["authorized_for_save"] and not row["publish"]


def test_strict_source_links_and_controlled_permissions():
    graph = analyze(
        SOURCE,
        QS,
        proposals=[
            {
                "subject": "甲馆",
                "relation": "位于",
                "answer": "长沙",
                "quote": "甲馆位于长沙。",
                "direction": "正向",
            }
        ],
    )
    p = compile_instruction(SOURCE, QS, graph, selection="full")
    assert p["query_evidence"][0]["evidence"][0]["text"] == "甲馆位于长沙。"
    assert apply_mechanism(SOURCE, "direct_answer", QS, graph)["text"] != SOURCE
    graph["bindings"][0]["bt5"]["evidence"][0]["text"] = "外来主张"
    assert not compile_instruction(SOURCE, QS, graph, selection="full")[
        "query_evidence"
    ]
    assert (
        compile_instruction(SOURCE, QS, selection="single", budget=5)[
            "operations"
        ].__len__()
        == 1
    )
    assert compile_instruction(SOURCE, QS, budget=0)["operations"] == []
    assert (
        compile_instruction(SOURCE, QS, operations=["OP_10A"])["operations"][0][
            "operation_id"
        ]
        == "OP_10A"
    )
    for bad in [
        GRANT | {"revoked": True},
        GRANT | {"origin": "MODEL"},
        GRANT | {"quote": "甲馆设有300个座位。"},
        GRANT | {"valid_until": "2020-01-01"},
    ]:
        assert not compile_instruction(
            SOURCE, QS, mode="authorized", external_evidence=[bad], as_of="2026-12-29"
        )["authorized_evidence"]
    with pytest.raises(ValueError):
        compile_instruction(SOURCE, QS, operations=["OP_UNKNOWN"])
    with pytest.raises(ValueError):
        compile_instruction(SOURCE, QS, max_prompt_chars=8)


def test_partial_reassembly_is_version_bound_and_rechecked():
    s = "甲馆位于长沙。乙馆位于上海。丙馆位于南京。"
    c = s.replace("。", "。\n\n", 2)
    a, b = change_items(s, c)
    decisions = [
        {"id": a["id"], "decision": "accept"},
        {"id": b["id"], "decision": "reject"},
    ]
    result = review_items(s, c, decisions)
    assert result["text"] == s.replace("。", "。\n\n", 1)
    assert "recheck" in result and not result["save"]
    with pytest.raises(ValueError):
        review_items(s, c + "新句。", decisions)
    with pytest.raises(ValueError):
        review_items(s, c, [a, a])
    assert review_items(s, c, decisions, revoked=True)["text"] == s
