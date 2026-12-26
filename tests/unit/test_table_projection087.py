from geo.build_strategy import execute
from geo.build_verify.table_projection import independently_project
from scripts.probe_table087 import ORIGINAL, QUOTES, fixture, probe


def test_exact_projection_preserves_original_scope_and_keeps_write_gate():
    result = probe()
    assert result["prerequisite"] == "BOUND"
    assert result["row_projection"] == "EXACT"
    assert result["document_gate"] == "BLOCKED"
    assert "TABLE_OR_CITATION_CHANGED" in result["findings"]
    assert tuple(ORIGINAL[a:b] for a, b in result["source_spans"]) == QUOTES


def test_independent_projection_rejects_changed_units_new_rows_and_missing_authority():
    payload, _receipt = fixture()
    candidate = execute("OP_04A", payload)["text"]
    proof = independently_project(ORIGINAL, candidate, QUOTES)
    assert proof is not None
    new_table = candidate[proof.start : proof.end]
    owner_swapped = new_table.replace("青栈甲型", "青栈临时型")
    altered_unit = new_table.replace("120千瓦", "120瓦")
    missing_condition = new_table.replace("在标准工况下", "", 1)
    injected = new_table + "\n| 青栈新增型 | 在标准工况下额定功率为180千瓦。 |"
    for table in (owner_swapped, altered_unit, missing_condition, injected):
        edited = candidate[: proof.start] + table + candidate[proof.end :]
        assert independently_project(ORIGINAL, edited, QUOTES) is None
    assert independently_project(ORIGINAL, candidate, QUOTES[:1]) is None
    assert (
        independently_project(
            ORIGINAL, candidate.replace("维护记录", "删去记录", 1), QUOTES
        )
        is None
    )
    assert (
        execute(
            "OP_04A", payload | {"frozen": [[payload["start"], payload["start"] + 1]]}
        )["reason"]
        == "FROZEN_RANGE"
    )
