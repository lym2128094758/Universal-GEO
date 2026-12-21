"""WP04 request and response models."""

from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, JsonValue, StringConstraints

ShortText = Annotated[
    str, StringConstraints(strip_whitespace=True, min_length=1, max_length=200)
]
ProjectStatus = Literal["active", "archived"]
InputFormat = Literal["text", "markdown", "html"]


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False)


class ProjectFields(Input):
    name: ShortText
    description: str = Field(default="", max_length=4000)
    business_type: ShortText = "general"
    status: ProjectStatus = "active"
    industry_id: ShortText | None = None
    brand_id: UUID | None = None
    product_id: UUID | None = None
    target_platform_ids: list[ShortText] = Field(default_factory=list, max_length=25)
    project_config: dict[str, JsonValue] = Field(default_factory=dict)


class ProjectPatch(Input):
    name: ShortText | None = None
    description: str | None = Field(default=None, max_length=4000)
    business_type: ShortText | None = None
    status: ProjectStatus | None = None
    industry_id: ShortText | None = None
    brand_id: UUID | None = None
    product_id: UUID | None = None
    target_platform_ids: list[ShortText] | None = Field(default=None, max_length=25)
    project_config: dict[str, JsonValue] | None = None


class ProjectView(ProjectFields):
    project_id: UUID
    tenant_id: UUID
    created_at: datetime
    updated_at: datetime


class ArticleImport(Input):
    project_id: UUID
    title: ShortText
    input_format: InputFormat
    content: str = Field(min_length=1, max_length=1_048_576)
    article_id: UUID | None = None
    parent_version_id: UUID | None = None


class ArticleView(BaseModel):
    source_article_id: UUID
    project_id: UUID | None
    tenant_id: UUID
    root_family_id: UUID
    version_id: UUID | None
    version_num: int | None
    parent_version_id: UUID | None
    title: str
    summary: str
    content_sha256: str
    source_type: str | None
    input_format: InputFormat | None
    created_at: datetime
    updated_at: datetime
    lineage: list[dict[str, JsonValue]] = Field(default_factory=list)


class VersionView(ArticleView):
    content_markdown: str
    raw_content: str | None
    raw_body_uri: str
    raw_html_uri: str


class ImportView(BaseModel):
    article: ArticleView
    deduplicated: bool
