from geo.build_planning.local_evaluation import LocalEvidence, unbound_query_insertions
from scripts.probe_reward079 import measure

QUESTION = "云岚馆如何预约？"
BASE = "云岚馆接受持证读者在阅览台现场预约。"


def test_fixed_replay_hard_gate_and_eligible_control():
    result = measure()["cases"]
    assert result["query_leak"]["selection"] == "QUERY_LEAKAGE"
    assert result["irrelevant_query"]["selection"] == "UNOBSERVED"
    assert result["literal_return"]["score"] == 0
    assert result["literal_return"]["cost"]["attempted_edit_characters"] == 24
    assert result["fixed_window_positive"]["preferred"]
    assert all(
        not row["preferred"]
        for name, row in result.items()
        if name != "fixed_window_positive"
    )
    assert all(
        result[name]["score"] is None
        for name in (
            "condition_removed",
            "number_changed",
            "wrong_subject",
            "unlicensed_expansion",
        )
    )


def test_query_echo_does_not_confuse_a_complete_supported_answer():
    echo = BASE + "\n\n" + "## " + QUESTION
    assert unbound_query_insertions(BASE, echo, [QUESTION]) == 1
    assert unbound_query_insertions(echo, echo, [QUESTION]) == 0
    orphan = BASE + "\n\n问：" + QUESTION + "\n答：办理手续仅需线上提交。"
    assert unbound_query_insertions(BASE, orphan, [QUESTION]) == 1
    approved = BASE + "\n\n问：" + QUESTION + "\n答：" + BASE
    assert unbound_query_insertions(BASE, approved, [QUESTION]) == 0
    evaluated = LocalEvidence(BASE, [QUESTION]).compare(echo, verdict="PASS")
    assert evaluated["score"] is None and evaluated["status"] == "QUERY_LEAKAGE"
