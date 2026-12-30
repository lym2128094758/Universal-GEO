"""Reference-only, offline research observations. Never infer an action or settlement."""

from datetime import datetime
from typing import Literal

from pydantic import AwareDatetime, BaseModel, ConfigDict, Field, model_validator

from geo.build_learning.paired_feedback import Feedback


class Offer(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    ordinal: int = Field(ge=0)
    operation: str = Field(min_length=1)
    version: str = Field(min_length=1)
    body_ref: str | None
    eligible: bool
    verification: str = Field(min_length=1)
    generated: bool
    cost: int = Field(ge=0)


class Observation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True, strict=True)
    family: str = Field(min_length=1)
    article_version: str = Field(min_length=1)
    query_cluster: str = Field(min_length=1)
    question_ref: str = Field(min_length=1)
    arm: Literal["A", "B", "C", "D"]
    environment: str = Field(min_length=1)
    pool_ref: str = Field(min_length=1)
    offers: tuple[Offer, ...]
    chosen: int = Field(ge=0)
    decision_reason: str = Field(min_length=1)
    execution: Literal["IDENTITY", "REPLAYED", "NOT_RUN"]
    answer_ref: str | None
    answer_match: bool | None
    strict: bool | None
    baseline_strict: bool | None
    adjudication_ref: str | None
    tokens: int | None = Field(ge=0)
    available: AwareDatetime | None
    decided: AwareDatetime | None
    settled: AwareDatetime | None
    valid_until: AwareDatetime | None

    @model_validator(mode="after")
    def check(self):
        indices = [r.ordinal for r in self.offers]
        if sorted(indices) != list(range(len(indices))) or self.chosen not in indices:
            raise ValueError("incomplete pool")
        x = self.selected()
        originals = [r for r in self.offers if r.operation == "ORIGINAL"]
        if (
            len(originals) != 1
            or not originals[0].eligible
            or originals[0].verification != "IDENTITY"
        ):
            raise ValueError("original required")
        if x.operation != "ORIGINAL" and (
            x.verification != "PENDING_REVIEW" or x.body_ref == originals[0].body_ref
        ):
            raise ValueError("unverified or identical action")
        if any(
            r.eligible
            and (
                not r.generated
                or not r.body_ref
                or r.verification not in {"IDENTITY", "PENDING_REVIEW"}
            )
            for r in self.offers
        ):
            raise ValueError("ineligible exposure")
        if not x.eligible or (self.execution == "IDENTITY") != (
            x.operation == "ORIGINAL"
        ):
            raise ValueError("selection drift")
        if self.execution == "NOT_RUN" and self.answer_ref:
            raise ValueError("unobserved action")
        if (
            self.answer_match is not None or self.strict is not None
        ) and not self.answer_ref:
            raise ValueError("detached outcome")
        if self.strict and not self.answer_match:
            raise ValueError("joint endpoint")
        if self.execution == "IDENTITY" and self.strict != self.baseline_strict:
            raise ValueError("identity drift")
        times = [self.available, self.decided, self.settled, self.valid_until]
        if any(times) and not (
            all(times)
            and self.available <= self.decided <= self.settled < self.valid_until
        ):
            raise ValueError("time leakage")
        return self

    def selected(self):
        return next(r for r in self.offers if r.ordinal == self.chosen)

    def paired(self, cutoff: datetime):
        if cutoff.utcoffset() is None:
            raise ValueError("time zone required")
        x = self.selected()
        if (
            self.execution != "REPLAYED"
            or self.strict is None
            or self.baseline_strict is None
            or self.settled is None
            or not self.settled < cutoff < self.valid_until
        ):
            return None
        return Feedback(
            self.family,
            self.article_version,
            x.operation,
            self.decided,
            self.available,
            self.settled,
            self.valid_until,
            float(self.baseline_strict),
            float(self.strict),
            float(x.cost),
            "LOCAL_MODEL_CITATION",
        )
