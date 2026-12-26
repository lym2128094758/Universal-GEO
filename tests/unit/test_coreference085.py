from scripts.probe_coreference085 import cases, exercise_recipes, heading_anchor


def test_exact_heading_anchor_does_not_resolve_competing_entities_or_scope():
    by_id = {row[0]: row[1:3] for row in cases()}
    source, candidate = by_id["unique_heading"]
    anchor = heading_anchor(source, candidate)
    assert anchor["status"] == "UNIQUE_ADJACENT_HEADING"
    a, b = anchor["mention_span"]
    assert source[a:b] == "该系统"
    assert candidate[a : a + len(anchor["entity"])] == anchor["entity"]
    for case in (
        "ambiguous_entities",
        "wrong_entity",
        "condition_omission",
        "explicit_polarity",
    ):
        assert heading_anchor(*by_id[case]) == {"status": "UNRESOLVED"}


def test_existing_write_gate_retains_independent_review():
    report = exercise_recipes()
    assert report["predecessor"] == {"operation": "OP_09A", "verdict": "PASS"}
    assert report["independent_status"] == "REVIEW_REQUIRED"
    assert report["independent_findings"] == ["ORIGINAL_CLAIM_OMITTED"]
    assert report["negative_paths"] == {
        "missing_predecessor": "MISSING_PREDECESSOR",
        "ambiguous": "AMBIGUOUS_ENTITY",
        "frozen": "FROZEN_RANGE",
    }
