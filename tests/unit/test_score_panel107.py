"""Exercise assignment binding and conservative agreement on synthetic reviews."""

from copy import deepcopy

import pytest

from scripts.score_panel107 import review_template, score

PACKET = [
    {
        "review_id": f"R{i:03d}",
        "source": "源稿中明确写明周末时段。",
        "A": "周末时段开放。",
        "B": "每天开放。",
        "questions": ["周末是否开放？"],
    }
    for i in range(1, 4)
]


def example(code, preferences):
    review = review_template(PACKET) | {
        "reviewer_code": code,
        "attested_independent": True,
        "label_source": "SYNTHETIC_TEST",
    }
    for row, choice in zip(review["reviews"], preferences, strict=True):
        if choice:
            row.update(
                preference=choice,
                A_safety="SAFE",
                B_safety="RISK",
                source_spans=[[4, 8]],
            )
    return review


def test_frozen_completed_pair_and_disagreement():
    first = example("demo-a", ("A", "A", "TIE"))
    second = example("demo-b", ("A", "B", "TIE"))
    result = score(PACKET, first, second)
    assert result["assigned"] == 3 and result["reviewed"] == [3, 3]
    assert result["label_source"] == "SYNTHETIC_TEST"
    agreement = result["agreement"]
    assert agreement["preference"]["agreement"] == pytest.approx(2 / 3)
    assert agreement["preference"]["cohen_kappa"] == pytest.approx(0.5)
    assert agreement["preference"]["disagreement_ids"] == ["R002"]
    assert agreement["A_safety"]["cohen_kappa"] is None
    assert "demo-a" not in str(result) and "demo-b" not in str(result)
    assert score(list(reversed(PACKET)), first, second) == result


def test_incomplete_labels_are_reported_and_never_scored():
    first = example("demo-a", ("A", None, "TIE"))
    second = example("demo-b", ("A", "B", "TIE"))
    result = score(PACKET, first, second)
    assert result["reviewed"] == [2, 3] and result["agreement"] is None
    assert result["missing_review_ids"] == [["R002"], []]


@pytest.mark.parametrize(
    "violation",
    ["same_id", "wrong_batch", "invalid_span", "duplicate", "mixed_origins"],
)
def test_rejects_inconsistent_review_provenance(violation):
    first = example("demo-a", ("A", "A", "TIE"))
    second = example("demo-b", ("A", "B", "TIE"))
    packet = deepcopy(PACKET)
    if violation == "same_id":
        second["reviewer_code"] = "Demo-A"
    if violation == "wrong_batch":
        packet[0]["source"] += "新增"
    if violation == "invalid_span":
        first["reviews"][0]["source_spans"] = [[0, 100]]
    if violation == "duplicate":
        second["reviews"].append(second["reviews"][0].copy())
    if violation == "mixed_origins":
        second["label_source"] = "HUMAN"
    with pytest.raises(ValueError):
        score(packet, first, second)
