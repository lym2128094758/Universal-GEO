"""Isolated experiment contracts. No live observation is admitted by this module."""

import hashlib
import json
from datetime import datetime
from enum import StrEnum
from random import Random
from typing import Annotated, Literal
from uuid import UUID

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from geo.shared.contracts.enums import ExperimentStatus

Metric = Annotated[str, Field(pattern=r"^M(?:0[1-9]|1[0-4])$")]
Platform = Literal[
    "doubao", "deepseek", "kimi", "yuanbao", "tongyi", "wenxin", "chatgpt", "gemini"
]
Text = Annotated[str, Field(min_length=1, max_length=300)]


class Strict(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, allow_inf_nan=False)


class Phase(StrEnum):
    DRAFT = "DRAFT"
    REGISTERED = "REGISTERED"
    APPROVED = "APPROVED"
    READY = "READY"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    STOPPED = "STOPPED"
    COLLECTING = "COLLECTING"
    ANALYZING = "ANALYZING"
    SETTLED = "SETTLED"
    HARM = "HARM"
    ARCHIVED = "ARCHIVED"


EDGES = {
    Phase.DRAFT: {Phase.REGISTERED},
    Phase.REGISTERED: {Phase.APPROVED},
    Phase.APPROVED: {Phase.READY},
    Phase.READY: {Phase.RUNNING},
    Phase.RUNNING: {Phase.PAUSED, Phase.STOPPED, Phase.HARM},
    Phase.PAUSED: {Phase.RUNNING, Phase.STOPPED, Phase.HARM},
    Phase.STOPPED: {Phase.COLLECTING},
    Phase.COLLECTING: {Phase.ANALYZING},
    Phase.ANALYZING: {Phase.SETTLED},
    Phase.SETTLED: {Phase.ARCHIVED},
    Phase.HARM: {Phase.ARCHIVED},
}
STATUS = dict.fromkeys(Phase, ExperimentStatus.EXP_RUNNING) | {
    Phase.DRAFT: ExperimentStatus.EXP_DRAFT,
    Phase.REGISTERED: ExperimentStatus.EXP_PREREGISTERED,
    Phase.APPROVED: ExperimentStatus.EXP_PREREGISTERED,
    Phase.READY: ExperimentStatus.EXP_PREREGISTERED,
    Phase.HARM: ExperimentStatus.EXP_STOPPED_HARM,
    Phase.SETTLED: ExperimentStatus.EXP_SETTLED,
    Phase.ARCHIVED: ExperimentStatus.EXP_ARCHIVED,
}


class Arm(Strict):
    arm_id: Text
    kind: Literal[
        "original",
        "strategy",
        "combination",
        "parameter",
        "model",
        "template",
        "human",
        "no_op",
    ]
    weight: Annotated[int, Field(gt=0, le=1000)] = 1
    strategy_versions: tuple[tuple[Text, Text], ...] = ()
    model_version: Text | None = None
    template_version: Text | None = None
    parameters: dict[str, float | str | bool] = Field(default_factory=dict)


class UnitBinding(Strict):
    family: UUID
    stratum: str = ""
    pair: UUID | None = None
    side: Literal[0, 1] | None = None


class Design(Strict):
    version: Text
    name: Text
    question: Text
    hypothesis: Text
    primary: tuple[Metric, ...] = Field(min_length=1)
    secondary: tuple[Metric, ...] = ()
    safeguards: tuple[Metric, ...] = Field(min_length=1)
    allocation: Literal["fixed", "randomized", "stratified", "paired", "factorial_2x2"]
    unit: Literal["root_family_id"] = "root_family_id"
    seed: int
    arms: tuple[Arm, ...] = Field(min_length=1, max_length=12)
    article_families: tuple[UUID, ...] = Field(min_length=1)
    query_families: tuple[UUID, ...] = Field(min_length=1)
    unit_bindings: tuple[UnitBinding, ...] | None = None
    platforms: tuple[Platform, ...] = Field(min_length=1)
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    budget_cny: Annotated[int, Field(ge=0)]
    minimum_units: Annotated[int, Field(gt=0)]
    stopping_rule: Text
    exclusion_rule: Text
    analysis: Text

    @model_validator(mode="after")
    def valid_design(self) -> "Design":
        ids = {a.arm_id for a in self.arms}
        if len(ids) != len(self.arms) or self.starts_at >= self.ends_at:
            raise ValueError("Nonunique group or invalid observation window.")
        if (
            len(set(self.article_families)) != len(self.article_families)
            or len(set(self.query_families)) != len(self.query_families)
            or len(self.article_families) < self.minimum_units
        ):
            raise ValueError("Invalid preregistered sample.")
        if self.allocation == "fixed" and len(ids) != 1:
            raise ValueError("Fixed control requires one arm.")
        if self.allocation == "paired" and (
            len(ids) != 2 or self.arms[0].weight != self.arms[1].weight
        ):
            raise ValueError("Paired assignment requires two equal arms.")
        if self.allocation == "factorial_2x2" and (
            ids != {"G00", "G10", "G01", "G11"}
            or len({a.weight for a in self.arms}) != 1
        ):
            raise ValueError("Factorial cells require equal 2x2 allocation.")
        if self.unit_bindings is not None:
            if len(self.unit_bindings) != len(self.article_families) or {
                item.family for item in self.unit_bindings
            } != set(self.article_families):
                raise ValueError(
                    "Unit bindings must describe each preregistered family once."
                )
            cells: dict[UUID, set[int]] = {}
            for item in self.unit_bindings:
                if self.allocation == "paired":
                    if item.pair is None or item.side is None:
                        raise ValueError("Paired units require fixed pair sides.")
                    seen = cells.setdefault(item.pair, set())
                    if item.side in seen:
                        raise ValueError("Duplicate pair side.")
                    seen.add(item.side)
                elif item.pair is not None or item.side is not None:
                    raise ValueError("Unpaired design cannot preregister pairs.")
                if bool(item.stratum) != (self.allocation == "stratified"):
                    raise ValueError("Stratum must match the allocation method.")
            if any(sides != {0, 1} for sides in cells.values()):
                raise ValueError("Pairs must be complete.")
        return self


def prereg_hash(design: Design) -> str:
    layout = design.model_dump(mode="json")
    if design.unit_bindings is None:
        layout.pop("unit_bindings")
    raw = json.dumps(layout, sort_keys=True, separators=(",", ":"))
    return hashlib.sha256(raw.encode()).hexdigest()


def allocate(
    design: Design,
    family: UUID,
    stratum: str = "",
    pair: UUID | None = None,
    side: int | None = None,
) -> tuple[str, float | None]:
    if family not in design.article_families:
        raise ValueError("Family was not preregistered.")
    if design.unit_bindings is not None:
        unit = next(item for item in design.unit_bindings if item.family == family)
        if (unit.stratum, unit.pair, unit.side) != (stratum, pair, side):
            raise ValueError("Allocation metadata differs from preregistration.")
    if design.allocation == "fixed":
        return design.arms[0].arm_id, None
    if design.allocation == "paired":
        if pair is None or type(side) is not int or side not in (0, 1):
            raise ValueError("Paired assignment requires a pair ID and side.")
        index = Random(f"{design.seed}:{pair}").randrange(2) ^ side
        return design.arms[index].arm_id, 0.5
    if (
        pair is not None
        or side is not None
        or ((design.allocation == "stratified") != bool(stratum))
    ):
        raise ValueError("Allocation metadata does not match the design.")
    total = sum(a.weight for a in design.arms)
    draw = Random(f"{design.seed}:{family}:{stratum}").randrange(total)
    for arm in design.arms:
        if draw < arm.weight:
            return arm.arm_id, arm.weight / total
        draw -= arm.weight
    raise AssertionError("Invalid weight total.")


class SimObservation(Strict):
    source: Literal["SIMULATED"] = "SIMULATED"
    family_id: UUID
    query_family: UUID
    arm_id: Text
    platform: Platform
    surface: Literal["model_api", "consumer_web", "mobile"]
    product_version: Text
    repeat_index: Annotated[int, Field(ge=0)]
    captured_at: datetime
    state: Literal["observed", "not_online", "no_answer", "failed"]
    web_search: bool | None = None
    brand_mentioned: bool | None = None
    target_cited: bool | None = None
    page_cited: bool | None = None
    citation_rank: Annotated[int, Field(gt=0)] | None = None
    fact_safe: bool | None = None

    @model_validator(mode="after")
    def states_match(self) -> "SimObservation":
        if self.captured_at.tzinfo is None:
            raise ValueError("Observation time lacks a timezone.")
        if self.state != "observed" and any(
            value is not None
            for value in (
                self.target_cited,
                self.page_cited,
                self.citation_rank,
                self.fact_safe,
            )
        ):
            raise ValueError("Censored observations cannot carry exposure outcomes.")
        if self.state in {"no_answer", "failed"} and self.brand_mentioned is not None:
            raise ValueError("Missing responses cannot carry mention ranks.")
        if self.state == "not_online" and self.web_search is not False:
            raise ValueError("Offline observation needs confirmed offline state.")
        if self.citation_rank is not None and self.target_cited is not True:
            raise ValueError("Citation rank requires a verified target citation.")
        return self
