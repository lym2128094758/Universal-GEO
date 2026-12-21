"""基础持久化记录模型。"""

from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, JsonValue

from geo.domain.state_machines import StrategyLifecycle

Sha256 = Annotated[str, Field(pattern=r"^[a-f0-9]{64}$")]


class Record(BaseModel):
    model_config = ConfigDict(extra="forbid")

    schema_version: Literal["1.0"] = "1.0"


class ProjectRecord(Record):
    tenant_id: UUID
    portfolio_id: UUID
    portfolio_name: str
    domain: str
    created_at: AwareDatetime


class ArticleRecord(Record):
    tenant_id: UUID
    source_article_id: UUID
    portfolio_id: UUID | None = None
    root_family_id: UUID
    title: str
    raw_body_uri: str
    raw_html_uri: str
    content_sha256: Sha256
    original_published_at: AwareDatetime | None = None
    created_at: AwareDatetime


class ArticleVersionRecord(Record):
    tenant_id: UUID
    version_id: UUID
    source_article_id: UUID
    parent_version_id: UUID | None = None
    origin_type: Literal["human_original", "system_generated", "human_edited"]
    version_num: Annotated[int, Field(ge=0)]
    content_markdown: str
    created_at: AwareDatetime


class FactRecord(Record):
    tenant_id: UUID
    claim_id: UUID
    source_material_id: UUID
    entity_key: str
    claim_text: str
    source_tier: Literal["A", "B", "C", "D"]
    valid_from: AwareDatetime
    valid_to: AwareDatetime | None = None


class StrategyRecord(Record):
    strategy_id: Annotated[str, Field(min_length=1)]
    strategy_version: Annotated[str, Field(min_length=1)]
    version_num: Annotated[int, Field(ge=1)]
    strategy_name: str
    dsl_payload: dict[str, JsonValue]
    lifecycle_status: StrategyLifecycle = StrategyLifecycle.S2_CANDIDATE_DSL
    created_at: AwareDatetime


class ExperimentRecord(Record):
    tenant_id: UUID | None = None
    experiment_id: UUID
    design_type: Literal["matched_pair_rct", "cluster_rct", "did_quasi", "switchback"]
    prereg_config_jsonb: dict[str, JsonValue]
    preregistration_hash: Sha256 | None = None
    cluster_unit_key: str
    sample_size_assumptions: dict[str, JsonValue]
    created_at: AwareDatetime
