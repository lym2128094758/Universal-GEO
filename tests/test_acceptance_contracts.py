from pathlib import Path

import pytest
import yaml
from pydantic import TypeAdapter, ValidationError

from geo.domain.state_machines import StrategyLifecycle
from geo.shared.contracts import enums
from geo.shared.contracts.v1 import CandidateEvaluation, DecisionResult, FeedbackRecord


@pytest.mark.parametrize(
    "enum_type",
    [
        enums.ActionType,
        enums.FunnelStage,
        enums.AttributionType,
        StrategyLifecycle,
        enums.EvidenceLevel,
        enums.ExperimentStatus,
        enums.FailureType,
        enums.CollectionStatus,
    ],
)
def test_unknown_enum_is_rejected(enum_type: type) -> None:
    with pytest.raises(ValidationError):
        TypeAdapter(enum_type).validate_python("UNREGISTERED_VALUE")


def test_required_action_codes_and_frozen_count() -> None:
    assert len(enums.ActionType) == 13
    assert {
        "NO_OP",
        "REQUEST_MISSING_FACTS",
        "HOLD_PUBLISH",
        "REJECT_UNRECOVERABLE",
    } <= {action.value for action in enums.ActionType}
    assert DecisionResult.model_fields["action_mode"].annotation is enums.ActionType
    assert (
        FeedbackRecord.model_fields["attribution_status"].annotation
        is enums.AttributionType
    )


def test_ranking_payload_cannot_claim_observed_causal_effect() -> None:
    fields = {
        "strategy_id": "fixture",
        "raw_rank_score": 42,
        "calibrated_uplift": 0.03,
        "uncertainty_std": 0.1,
        "risk_prob": 0.05,
    }
    assert CandidateEvaluation.model_validate(fields).raw_rank_score == 42
    with pytest.raises(ValidationError):
        CandidateEvaluation.model_validate({**fields, "ate_estimate": 0.3})


def test_compose_acceptance_wiring_static() -> None:
    compose = yaml.safe_load(
        (Path(__file__).resolve().parents[1] / "docker-compose.yml").read_text(
            encoding="utf-8"
        )
    )["services"]
    assert compose["db"]["mem_limit"] == "2g"
    health = compose["db"]["healthcheck"]["test"]
    assert health[0] == "CMD-SHELL"
    assert (
        "pg_isready" in health[1]
        and "btree_gist" in health[1]
        and "vector" in health[1]
    )
    for service, command in (("migrate", "migrate"), ("smoke", "test")):
        assert compose[service]["depends_on"]["db"]["condition"] == "service_healthy"
        assert compose[service]["command"][-2:] == [
            "scripts/docker_database.py",
            command,
        ]
