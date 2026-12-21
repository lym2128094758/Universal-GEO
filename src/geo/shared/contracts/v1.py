"""The sixteen wire contracts of V1.0 §7.2."""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import (
    AwareDatetime,
    BaseModel,
    ConfigDict,
    Field,
    JsonValue,
    model_validator,
)

from geo.domain.state_machines import StrategyLifecycle
from geo.shared.contracts.core import Sha256
from geo.shared.contracts.enums import (
    ActionType,
    AttributionType,
    CollectionStatus,
    EvidenceLevel,
    ExperimentStatus,
    FailureType,
    FunnelStage,
)

JsonObject = dict[str, JsonValue]
Count = Annotated[int, Field(ge=0)]
PositiveCount = Annotated[int, Field(gt=0)]
Rate = Annotated[float, Field(ge=0, le=1)]
Probability = Annotated[float, Field(gt=0, le=1)]
Surface = Literal[
    "consumer_app", "consumer_web", "official_web_api", "search_api", "local_rag"
]
Origin = Literal["human_original", "system_generated", "human_edited"]


class Contract(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    schema_version: Literal["1.0"]


class TenantContract(Contract):
    # The common envelope allows these IDs on pre-envelope §7.2 examples.
    tenant_id: UUID | None = None
    trace_id: UUID | None = None


class ArticleBlock(BaseModel):
    block_id: str
    heading_path: str
    text: str


class ArticleSnapshot(TenantContract):
    snapshot_id: UUID
    tenant_id: UUID
    root_family_id: UUID
    origin_type: Origin
    version_num: Count
    raw_html_uri: str
    content_sha256: Sha256
    blocks: list[ArticleBlock]
    immutable_block_ids: list[str]
    ax_audit: JsonObject
    created_at: AwareDatetime


class FactRecord(TenantContract):
    fact_id: UUID
    tenant_id: UUID
    zone_type: Literal["fact"]
    source_tier: Literal["A", "B", "C", "D"]
    entity_key: str
    claim_text: str
    numeric_payload: JsonObject
    valid_from: AwareDatetime
    valid_to: AwareDatetime | None
    claim_status: Literal["ACTIVE", "SUPERSEDED", "DISPUTED", "RETRACTED"]
    source_material_id: UUID
    scope_conditions: JsonObject

    @model_validator(mode="after")
    def check_valid_period(self) -> "FactRecord":
        if self.valid_to is not None and self.valid_to <= self.valid_from:
            raise ValueError("valid_to must follow valid_from")
        return self


class DirectionEvidence(BaseModel):
    eb_uplift_mean: float
    eb_ci_lo: float
    sim_case_lift: float
    neg_fail_rate_30d: Annotated[float, Field(ge=-1, le=0)]


class ContextEvidence(BaseModel):
    eb_ci_hi: float
    ci_width: Annotated[float, Field(ge=0)]
    log_n_eff: float
    recency_decay: float
    trend_slope: float
    evidence_tier_score: float
    sim_case_sim: float
    industry_platform_delta: float


class EvidenceRecord(Contract):
    strategy_id: str
    as_of_ts: AwareDatetime
    platform_id: str
    surface_type: Surface
    e_dir: DirectionEvidence
    e_ctx: ContextEvidence
    evidence_level: EvidenceLevel | None = None


class QueryContext(TenantContract):
    query_cluster_id: UUID
    domain: str
    primary_query: Annotated[str, Field(min_length=1)]
    fanout_queries: list[str]
    intent_type: Literal[
        "definition", "comparison", "howto", "troubleshooting", "review"
    ]
    is_branded: bool


class PlatformContext(Contract):
    platform_id: str
    surface_type: Surface
    target_carrier: Literal["official_web", "zhihu", "wechat_mp", "media"]
    canary_drift_status: Literal["STABLE", "DRIFT_ALERT"]
    risk_aversion_lambda: Annotated[float, Field(ge=0)]
    geo_region: str


class FeatureVector(TenantContract):
    manifest_version: str
    snapshot_id: UUID
    as_of_ts: AwareDatetime
    x_art: JsonObject
    x_sem: JsonObject
    dynamic_plugin_features: JsonObject


class StrategyDefinition(Contract):
    strategy_id: str
    version: str
    name: str | None = None
    lifecycle_status: StrategyLifecycle
    discovery_level: Annotated[str, Field(pattern=r"^L[1-5](?:_[A-Z][A-Z0-9_]*)?$")]
    applicable_conditions: list[str]
    exclusion_conditions: list[str]
    requires_new_facts: bool
    req_fact_types: list[str]
    edit_cost: Annotated[float, Field(ge=0)]
    conflict_strategy_ids: list[str]
    precedence_rank: int
    primitives: list[str]


class StrategyCandidate(Contract):
    strategy_id: str
    strategy_version: str
    is_feasible: bool
    infeasible_reason: str | None
    x_str: JsonObject
    evidence: EvidenceRecord


class CandidateEvaluation(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)

    strategy_id: str
    raw_rank_score: float
    calibrated_uplift: float
    uncertainty_std: Annotated[float, Field(ge=0)]
    risk_prob: Rate


class DecisionResult(TenantContract):
    trace_id: UUID
    policy_id: str
    action_mode: ActionType
    exploration_prob: Probability
    candidate_evaluations: list[CandidateEvaluation]
    selected_strategy_ids: list[str]
    missing_fact_requests: list[JsonObject]


class OptimizationStep(BaseModel):
    step_order: PositiveCount
    strategy_id: str
    target_block_ids: list[str]
    instruction: str


class OptimizationPlan(TenantContract):
    plan_id: UUID
    trace_id: UUID
    snapshot_id: UUID
    action_mode: ActionType
    max_edit_ratio: Rate
    immutable_block_ids: list[str]
    authorized_fact_ids: list[UUID]
    ordered_steps: list[OptimizationStep]


class BlockEdit(BaseModel):
    block_id: str
    action: str
    new_text: str


class GenerationResult(TenantContract):
    run_id: UUID
    plan_id: UUID
    provider_name: str
    model_snapshot_id: str
    prompt_version: str
    edits: list[BlockEdit]
    cited_fact_ids: list[UUID]
    token_in: Count
    token_out: Count
    api_cost_cny: Annotated[float, Field(ge=0)]
    latency_ms: Count


class VerificationResult(TenantContract):
    verification_id: UUID
    run_id: UUID
    overall_pass: bool
    violation_codes: list[str]
    frozen_blocks_intact: bool
    edit_ratio: Annotated[float, Field(ge=0)]
    shrink_ratio: Annotated[float, Field(le=1)]
    fact_conflict_count: Count
    cascade_conflict_count: Count
    rerank_delta: float
    failure_type: FailureType | None = None


class ExperimentPlan(TenantContract):
    experiment_id: UUID
    preregistration_hash: Sha256
    design_type: Literal["matched_pair_rct", "cluster_rct", "sdid"]
    treatment_strategy_id: str
    treatment_version: str
    unit_level: Literal["root_family_id", "query_cluster"]
    planned_units_per_arm: PositiveCount
    repeat_runs_r: PositiveCount
    power_assumptions: JsonObject
    milestone_days: list[Count]
    experiment_status: ExperimentStatus | None = None


class CitedURL(BaseModel):
    url: str
    rank: PositiveCount
    is_inline_cited: bool


class PlatformObservation(TenantContract):
    observation_id: UUID
    batch_id: UUID
    platform_id: str
    surface_type: Surface
    repeat_run_index: Count
    query_text: str
    is_canary_query: bool
    web_search_triggered: bool
    raw_response_uri: str
    cited_urls: list[CitedURL]
    captured_at: AwareDatetime
    collection_status: CollectionStatus | None = None


class FeedbackRecord(TenantContract):
    feedback_id: UUID
    experiment_id: UUID | None
    page_id: UUID
    platform_id: str
    surface_type: Surface
    milestone_day: Count
    funnel_status: FunnelStage
    label_tier: Literal[
        "T0_UNVERIFIED_DRAFT",
        "T1_LOCAL_SANDBOX_PROXY",
        "T2_HUMAN_EXPERT_VERIFIED",
        "T3_LIVE_CAUSAL_VERIFIED",
    ]
    citation_rate: Rate | None
    wilson_ci: tuple[Rate, Rate] | None
    attribution_status: AttributionType

    @model_validator(mode="after")
    def check_censoring(self) -> "FeedbackRecord":
        if self.funnel_status in {
            FunnelStage.CENSORED_PENDING,
            FunnelStage.CENSORED_NOT_INDEXED,
            FunnelStage.NON_EXPOSED,
        } and (self.citation_rate is not None or self.wilson_ci is not None):
            raise ValueError("censored observations cannot carry citation estimates")
        return self


class ResearchProposal(Contract):
    proposal_id: UUID
    proposal_type: Literal["NEW_FEATURE", "NEW_STRATEGY", "PARAM_TUNE"]
    hypothesis_summary: str
    dsl_payload: JsonObject
    novelty_verdict: JsonObject
    statistical_signature: str | None
    human_approver_id: str | None
    approval_signature: str | None
    status: Literal["DRAFT", "AUDITED", "APPROVED_FOR_EXP", "PROMOTED", "REJECTED"]

    @model_validator(mode="after")
    def check_promotion(self) -> "ResearchProposal":
        if self.status == "PROMOTED" and not all(
            (
                self.statistical_signature,
                self.human_approver_id,
                self.approval_signature,
            )
        ):
            raise ValueError("promoted proposals require evidence and human approval")
        return self
