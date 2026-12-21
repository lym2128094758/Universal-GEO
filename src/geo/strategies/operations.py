"""Candidate operation specifications. Only the byte-identity action has an executor."""

import re
from typing import Literal

from pydantic import BaseModel, ConfigDict, model_validator

OPERATION_TYPES = (
    "BODY_EDIT",
    "STRUCTURE_CHANGE",
    "FACT_SUPPLEMENT",
    "FACT_VERIFICATION",
    "QUALITY_CHECK",
    "RISK_PROTECTION",
    "TECHNICAL_RECOMMENDATION",
    "NO_CHANGE",
)


class Operation(BaseModel):
    model_config = ConfigDict(extra="forbid", frozen=True)
    operation_id: str
    parent_strategy_id: str
    name: str
    operation_type: Literal[
        "BODY_EDIT",
        "STRUCTURE_CHANGE",
        "FACT_SUPPLEMENT",
        "FACT_VERIFICATION",
        "QUALITY_CHECK",
        "RISK_PROTECTION",
        "TECHNICAL_RECOMMENDATION",
        "NO_CHANGE",
    ]
    operation_version: str
    target_scope: str
    required_inputs: tuple[str, ...]
    preconditions: tuple[str, ...]
    operation_spec: str
    expected_output: str
    protected_constraints: dict[str, bool]
    validation_rules: tuple[str, ...]
    risk_level: str
    implementation_status: Literal["DEFINITION_ONLY", "BYTE_IDENTITY"]
    source_reference: str

    @model_validator(mode="after")
    def check_definition(self) -> "Operation":
        match = re.fullmatch(r"OP_(0[1-9]|1[0-8])[A-E]", self.operation_id)
        if match is None or self.parent_strategy_id != f"STR_CORE_00{match[1]}":
            raise ValueError("Invalid operation ID or parent binding.")
        if not re.fullmatch(r"[0-9]+\.[0-9]+\.[0-9]+", self.operation_version):
            raise ValueError("Invalid operation version.")
        if self.protected_constraints != dict.fromkeys(
            ("respect_frozen_blocks", "no_unverified_facts", "no_fabricated_citations"),
            True,
        ):
            raise ValueError("Operation protections are mandatory.")
        inputs = (*self.required_inputs, *self.preconditions, *self.validation_rules)
        if not self.validation_rules or not all(
            s.strip()
            for s in (
                self.name,
                self.operation_spec,
                self.expected_output,
                self.source_reference,
                self.risk_level,
                *inputs,
            )
        ):
            raise ValueError("Operation requires inputs, validation and provenance.")
        if self.implementation_status == "BYTE_IDENTITY" and (
            self.operation_id != "OP_18A"
            or self.operation_type != "NO_CHANGE"
            or self.target_scope != "none"
        ):
            raise ValueError("Only the byte identity operation is implemented.")
        return self


def execute_operation(operation: Operation, original: bytes) -> bytes:
    if (
        operation.operation_id != "OP_18A"
        or operation.implementation_status != "BYTE_IDENTITY"
    ):
        raise ValueError("ERR_OPERATION_UNAVAILABLE")
    return original
