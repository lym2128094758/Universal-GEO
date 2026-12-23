from geo.experiments.fact_metrics import Evidence, Reference, State, evaluate


def test_fact_coverage_de_duplicates_and_budget_does_not_count_partial_chunk():
    hits = [
        Evidence("one", 5, frozenset({"a"}), frozenset({"time"})),
        Evidence("two", 5, frozenset({"a"})),
        Evidence("three", 7, frozenset({"b"}), wrong_entities=frozenset({"c"})),
    ]
    ref = Reference(
        frozenset({"a", "b"}), frozenset({"time", "unit"}), frozenset({"b"})
    )
    scored = evaluate(hits, ref, k=3, budget=10)["metrics"]
    assert scored["fact_coverage"]["value"] == 1
    assert scored["evidence_redundancy"]["value"] == 1 / 3
    assert scored["fact_coverage_context_budget"]["value"] == 0.5
    assert scored["qualifier_coverage"]["value"] == 0.5
    assert scored["wrong_entity_rate"]["value"] == 0.25
    assert scored["original_retention"]["value"] == 1
    assert scored["contradictory_evidence"]["state"] == State.UNKNOWN
    for hits, expected in (
        ([], 0),
        ([Evidence("conflict", 2, contradictions=frozenset({"a"}))], 1),
    ):
        classified = evaluate(
            hits,
            Reference(frozenset({"a"}), contradiction_labels_available=True),
            k=1,
            budget=10,
        )["metrics"]["contradictory_evidence"]
        assert classified["state"] == State.MEASURED
        assert classified["value"] == expected


def test_undefined_and_external_denominators_are_explicit():
    assert (
        evaluate([], Reference(frozenset()), k=1, budget=10)["metrics"][
            "fact_coverage"
        ]["state"]
        == State.NOT_APPLICABLE
    )
    assert (
        evaluate(None, Reference(frozenset({"a"})), k=1, budget=10)["metrics"][
            "fact_coverage"
        ]["state"]
        == State.MISSING
    )
    for state in (State.UNKNOWN, State.NOT_RUN):
        assert (
            evaluate([], Reference(frozenset(), label_state=state), k=1, budget=10)[
                "metrics"
            ]["fact_coverage"]["state"]
            == state
        )
    risk = evaluate(
        [Evidence("x", 1, wrong_entities=frozenset({"b"}))],
        Reference(frozenset(), external_required=True),
        k=1,
        budget=10,
    )
    assert risk["metrics"]["unsupported_answer_risk"]["value"] == 1
