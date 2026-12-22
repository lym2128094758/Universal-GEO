"""Scheme-zero J.1/J.2 ranker. Scores are heuristics, never causal estimates."""

import json
from dataclasses import asdict, dataclass
from math import sqrt
from pathlib import Path
from typing import Protocol

POLICY_PATH = Path(__file__).resolve().parents[3] / "configs" / "decision_table.yaml"


@dataclass(frozen=True)
class ScoreInputs:
    severity: float | None
    applicable: bool
    edit_cost: float
    edit_scope: float
    fact_risk: float
    protected_asset: bool
    evidence_score: float | None = None
    eb_mean: float | None = None
    historical_failure: float | None = None
    beta: tuple[float, float] | None = None


class RankerPort(Protocol):
    def score(self, inputs: ScoreInputs) -> dict: ...


def policy_config() -> dict:
    # JSON is a strict YAML 1.2 subset and keeps the runtime dependency set unchanged.
    return json.loads(POLICY_PATH.read_text(encoding="utf-8"))


def severity(
    value: float, target: float, boundary: float, *, higher_is_healthier: bool
) -> float:
    width = target - boundary if higher_is_healthier else boundary - target
    if width <= 0:
        raise ValueError("Defect boundaries must be ordered and distinct.")
    gap = target - value if higher_is_healthier else value - target
    return max(0.0, min(1.0, gap / width))


class ColdStartRanker:
    def __init__(self, config: dict):
        self.config = config

    def score(self, values: ScoreInputs) -> dict:
        cfg = self.config
        w = cfg["weights"]
        prior = cfg["priors"]
        observed = asdict(values)
        applied = {
            "severity": values.severity,
            "evidence": values.evidence_score
            if values.evidence_score is not None
            else prior["evidence"],
            "platform_match": prior["platform_match"],
            "expected_benefit": values.eb_mean
            if values.eb_mean is not None
            else prior["eb_mean"],
            "failure_rate": values.historical_failure
            if values.historical_failure is not None
            else prior["failure_rate"],
            "fact_risk": values.fact_risk,
            "asset_risk": values.protected_asset,
            "edit_cost": values.edit_cost,
            "edit_scope": values.edit_scope,
        }
        a, b = (
            values.beta
            if values.beta is not None
            else (prior["beta_alpha"], prior["beta_beta"])
        )
        deviation = sqrt(a * b / ((a + b) ** 2 * (a + b + 1)))
        penalty = (
            w["uncertainty_protected"] if values.protected_asset else w["uncertainty"]
        )
        terms = {
            "severity": None
            if values.severity is None
            else w["severity"] * values.severity,
            "evidence_platform": w["evidence"]
            * applied["evidence"]
            * applied["platform_match"],
            "eb": w["eb"] * applied["expected_benefit"],
            "uncertainty": -penalty * deviation,
            "edit_cost": -w["edit_cost"] * values.edit_cost,
            "edit_scope": -w["edit_scope"] * values.edit_scope,
            "fact_risk": -w["fact_risk"] * values.fact_risk,
            "failure_rate": -w["failure"] * applied["failure_rate"],
        }
        return {
            "score_type": "HEURISTIC_NON_CAUSAL",
            "policy_version": cfg["version"],
            "raw_rank_score": sum(terms.values())
            if values.applicable and values.severity is not None
            else None,
            "calibrated_uplift": None,
            "applicability": values.applicable,
            "historical_observations": observed,
            "applied": applied,
            "confidence": 1 - deviation,
            "uncertainty_std": deviation,
            "beta_parameters": [a, b],
            "terms": terms,
            "interaction": None,
            "prior_source": cfg["source"],
        }
