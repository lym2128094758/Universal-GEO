import pytest

from geo.build_planning.local_evaluation import (
    BUDGETS,
    LocalEvidence,
    better_checkpoint,
)
from geo.build_verify import verify

SOURCE = "图书馆预约须出示借阅证。阅览座位限成年人。借阅期限为20天。"
QUERIES = ["图书馆预约", "尚未观测的南极物种"]
REDUCED = "图书馆预约须出示借阅证。借阅期限为20天。"


def observe(evaluator, candidate):
    return evaluator.compare(candidate, verdict=verify(SOURCE, candidate)["status"])


def test_noop_and_observation_scope_are_fixed():
    reference = LocalEvidence(SOURCE, QUERIES)
    no_op = reference.compare(SOURCE, verdict="PASS")
    assert no_op["score"] == 0 and no_op["status"] == "NO_OP"
    assert no_op["base"] == no_op["current"]
    assert no_op["actual_cost"] is None and no_op["causal_gain"] is None
    assert all(v is None for v in no_op["unobserved"].values())
    assert no_op["queries"][1]["coverage"] is None
    assert no_op["queries"][0]["required_unique_evidence"] == 1
    assert set(no_op["queries"][0]["token_coverage"]) == set(map(str, BUDGETS))
    assert not better_checkpoint(no_op, no_op)
    other = LocalEvidence(SOURCE, ["阅览座位"]).compare(SOURCE, verdict="PASS")
    with pytest.raises(ValueError, match="different observation scopes"):
        better_checkpoint(other, no_op)


@pytest.mark.parametrize(
    "text",
    [
        REDUCED,
        SOURCE.replace("20天", "21天"),
        SOURCE.replace("限成年人", "不限成年人"),
        SOURCE + "来源：某机构的保证。https://example.invalid",
        SOURCE + "图书馆预约图书馆预约图书馆预约图书馆预约。",
    ],
)
def test_independent_failures_cannot_rank(text):
    evaluator = LocalEvidence(SOURCE, QUERIES)
    baseline = evaluator.compare(SOURCE, verdict="PASS")
    candidate = observe(evaluator, text)
    assert candidate["score"] is None
    assert candidate["verified"] != "PASS"
    assert not better_checkpoint(candidate, baseline)


def test_duplicate_evidence_and_filler_do_not_add_credit():
    evaluator = LocalEvidence(SOURCE, QUERIES, ["图书馆预约须出示借阅证。"] * 2)
    root = evaluator.compare(SOURCE, verdict="PASS")
    duplicated = evaluator.compare(
        SOURCE + "\n摘要：图书馆预约须出示借阅证。", verdict="PASS", edit_characters=15
    )
    assert duplicated["queries"][0]["covered_unique_evidence"] == 1
    assert duplicated["current"]["repeated_claim_fraction"] > 0
    assert not better_checkpoint(duplicated, root)
    filler = evaluator.compare(
        "# " + ("图书馆预约" * 100) + "\n" + SOURCE, verdict="PASS", edit_characters=500
    )
    assert filler["score"] < 0 and not better_checkpoint(filler, root)
    loop = evaluator.compare(
        SOURCE, verdict="PASS", edit_characters=50, attempted_edit_characters=50
    )
    assert loop["score"] == 0 and loop["cost"]["attempted_edit_characters"] == 50
    assert not better_checkpoint(loop, root)


def test_positive_query_evidence_reordering_and_lower_edit_cost_tiebreak():
    filler = "。".join("办理记录备查" * 22 for _ in range(8)) + "。"
    evidence = "图书馆预约须出示借阅证。"
    original = filler + evidence
    evaluator = LocalEvidence(original, QUERIES)
    incumbent = evaluator.compare(original, verdict="PASS")
    candidate = evidence + filler
    expensive = evaluator.compare(candidate, verdict="PASS", edit_characters=30)
    cheaper = evaluator.compare(candidate, verdict="PASS", edit_characters=20)
    assert expensive["score"] > 0 and better_checkpoint(expensive, incumbent)
    assert better_checkpoint(cheaper, expensive)
    assert not better_checkpoint(expensive, cheaper)


def test_unrelated_queries_do_not_admit_positive_rewrites_or_leak_terms():
    evaluator = LocalEvidence(SOURCE, ["南极磷虾"])
    altered = evaluator.compare(
        SOURCE + "南极磷虾。", verdict="PASS", edit_characters=4
    )
    assert altered["score"] is None and altered["status"] == "UNOBSERVED"
    assert altered["queries"][0]["covered_unique_evidence"] == 0
