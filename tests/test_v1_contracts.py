import json
from pathlib import Path

import pytest
from pydantic import ValidationError

from geo.shared.contracts import v1

EXAMPLES = json.loads(
    (Path(__file__).parent / "fixtures" / "v1_contract_examples_mock.json").read_text(
        encoding="utf-8"
    )
)
CONTRACTS = (
    v1.ArticleSnapshot,
    v1.FactRecord,
    v1.EvidenceRecord,
    v1.QueryContext,
    v1.PlatformContext,
    v1.FeatureVector,
    v1.StrategyDefinition,
    v1.StrategyCandidate,
    v1.DecisionResult,
    v1.OptimizationPlan,
    v1.GenerationResult,
    v1.VerificationResult,
    v1.ExperimentPlan,
    v1.PlatformObservation,
    v1.FeedbackRecord,
    v1.ResearchProposal,
)


@pytest.mark.parametrize("contract", CONTRACTS)
def test_frozen_example_round_trip(contract: type[v1.Contract]) -> None:
    example = EXAMPLES[contract.__name__]
    result = contract.model_validate(example)
    assert json.loads(result.model_dump_json(exclude_unset=True)) == example
    assert contract.model_validate_json(result.model_dump_json()) == result


@pytest.mark.parametrize(
    ("contract", "changes"),
    [
        (v1.ArticleSnapshot, {"created_at": "2026-12-19T08:00:00"}),
        (v1.FactRecord, {"zone_type": "marketing"}),
        (v1.DecisionResult, {"exploration_prob": 0}),
        (v1.FeedbackRecord, {"funnel_status": "CENSORED_PENDING"}),
        (v1.ResearchProposal, {"status": "PROMOTED"}),
    ],
)
def test_invalid_examples(
    contract: type[v1.Contract], changes: dict[str, object]
) -> None:
    with pytest.raises(ValidationError):
        contract.model_validate(EXAMPLES[contract.__name__] | changes)
