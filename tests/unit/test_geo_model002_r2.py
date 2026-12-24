from collections import Counter
from unittest.mock import patch

from geo.verification.evidence_alignment import classify
from scripts.geo_model002_r1_retrieval import evaluate
from scripts.geo_model002_r2_corpus import checked
from scripts.geo_model002_r2_run import input_case


def test_pilot003_labels_and_authorization_are_separate_from_editing():
    cases = checked()
    assert Counter(q["answerability"] for case in cases for q in case["questions"]) == {
        "SOURCE": 96,
        "AUTHORIZED_ONLY": 6,
        "UNANSWERABLE": 18,
    }
    for case in cases:
        for joint in (False, True):
            payload = input_case(case, joint)
            assert set(payload["questions"][0]) == {"query", "intent", "id"}
            for q in case["questions"]:
                if q["answerability"] != "SOURCE":
                    assert q["query_text"] not in payload["questions"][0]["query"]
            for paragraph in payload["frozen"]:
                assert paragraph in payload["source"].splitlines()
                assert not paragraph.startswith("#")


def test_retrieval_credits_reviewed_alias_only_for_its_own_fact():
    query = {
        "query": "客户能看备注吗？",
        "required": ["内部备注对客户不可见。"],
        "alternatives": [["客户看不到内部备注。"]],
    }
    assert classify(query["required"][0], "客户看不到内部备注。") == "UNRESOLVED"

    def score(body):
        with patch(
            "scripts.geo_model002_r1_retrieval.rank",
            return_value={"rrf": [{"key": "target:0"}]},
        ):
            return next(
                evaluate(
                    query,
                    {"target:0": body},
                    None,
                    lambda x: [(i, i + 1) for i in range(len(x))],
                )
            )

    result = score("客户看不到内部备注。")
    assert result["full_rule_supported"] and not result["full_lexical_match"]
    assert not score("客户可以看到内部备注。")["full_rule_supported"]
