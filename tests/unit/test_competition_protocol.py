import json
from uuid import UUID

import pytest

from geo.application.hybrid_retrieval import bm25
from geo.experiments.competition_metrics import measure
from scripts.freeze_competition140 import OriginalIndex
from scripts.run_competition139 import fixed_context, grade, model_prompt, passages


def test_fixed_source_prompt_keeps_rivals_and_hides_roles():
    peers = ["source one", "source two", "source three"]
    original = fixed_context("evidence here", peers, 2)
    edited = fixed_context("evidence\n\nhere", peers, 2)
    assert [r for r in original if r["role"] == "peer"] == [
        r for r in edited if r["role"] == "peer"
    ]
    payload = json.loads(model_prompt("question", edited).split("\n", 1)[1])
    assert [list(r) for r in payload["sources"]] == [["id", "text"]] * 4
    assert [r["id"] for r in payload["sources"]] == ["S01", "S02", "S03", "S04"]


def test_rechunked_revisions_include_only_one_target_version():
    original = passages("opening。evidence。", ["rival"])
    edited = passages("opening。\n\nevidence。", ["rival"])
    assert original == {"0/0": "opening。evidence。", "1/0": "rival"}
    assert edited == {"0/0": "opening。", "0/1": "evidence。", "1/0": "rival"}


def test_shared_literal_quote_leaves_source_attribution_unresolved():
    context = fixed_context("French capital is Paris", ["Paris is the capital"], 0)
    response = {
        "text": json.dumps(
            {
                "answer": "Paris",
                "citations": [{}, {"source": "S01", "quote": "capital is Paris"}],
            }
        )
    }
    scored = grade(response, context, ["Paris"])
    outcome = measure(
        {
            "context": context,
            "spans": ["Paris"],
            "grade": scored,
            "ranking": {"rrf_lexical_coverage": ["1/0", "1/1", "0/0"]},
        },
        body_original="Paris",
        body_effective="Paris\n\n",
    )
    assert outcome["effective_target_literal"] is True
    assert outcome["effective_target_only_literal"] is False
    assert outcome["first_target_citation"] == 2
    assert outcome["target_competition_citation_share"] == 0.5
    assert outcome["literal_quote_integrity"] == 0.5
    assert outcome["mrr"] == 0.5
    assert outcome["edit_characters"] == 2
    assert outcome["reviewed_factual_error_rate"] is None


def test_missing_model_output_is_missing_and_semantic_input_is_checked():
    context = fixed_context("Paris", ["London"], 0)
    scored = grade({"text": "truncated"}, context, ["Paris"])
    context_row = {"context": context, "spans": ["Paris"], "grade": scored}
    assert (
        measure(context_row, body_original="Paris", body_effective="Paris")[
            "local_target_citation"
        ]
        is None
    )
    with pytest.raises(ValueError, match="independent adjudication"):
        measure(
            context_row,
            body_original="Paris",
            body_effective="Paris",
            review={"provenance": "HEURISTIC"},
        )
    reviewed = measure(
        context_row,
        body_original="Paris",
        body_effective="Paris",
        review={
            "provenance": "INDEPENDENT_ADJUDICATION",
            "qualifier_omissions": [True, False],
            "required_supported": [True, True],
            "entity_correct": [True],
            "factual_errors": [False],
        },
    )
    assert reviewed["reviewed_complete_answer"] is True
    assert reviewed["reviewed_qualifier_omission_rate"] == 0.5


def test_cached_original_index_matches_existing_bm25():
    documents = {
        str(UUID(int=i)): body
        for i, body in enumerate(
            ["北京是首都", "北京和上海", "北京 北京旅游", "广州和深圳"], 1
        )
    }
    expected = bm25(
        "北京旅游", {UUID(key): body for key, body in documents.items()}, k1=1.2, b=0.75
    )
    cached = OriginalIndex(
        [{"id": key, "text": body} for key, body in documents.items()]
    )
    assert cached.ordering("北京旅游") == [
        str(key) for key in sorted(expected, key=lambda key: (-expected[key], str(key)))
    ]
