"""Validation boundary for the frozen and recursive GEO-DSL versions."""

import json
from functools import lru_cache
from math import isfinite
from pathlib import Path

from jsonschema import Draft202012Validator

from geo.strategies.operations import Operation
from geo.strategies.predicates import (
    DSLValidationError,
    FieldSpec,
    field_registry,
    validate_predicates,
)

CONFIGS = Path(__file__).resolve().parents[3] / "configs"
SCHEMAS = {
    "geo_dsl_v1.0": "geo_dsl_v1.schema.json",
    "geo_dsl_v1.1": "geo_dsl_v1_1.schema.json",
}
SEPARATE = frozenset(
    {
        "live_citation_rate",
        "current_success_rate",
        "current_platform_uplift",
        "experimental_ate",
        "approval_status",
        "approval_id",
        "lifecycle_status",
        "evidence_level",
    }
)


def parse_definition(source: str) -> dict:
    def object_pairs(pairs):
        entries = {}
        for key, value in pairs:
            if key in entries:
                raise ValueError("Repeated key")
            entries[key] = value
        return entries

    try:
        if len(source) > 128_000:
            raise ValueError("Oversized document")
        entry = json.loads(source, object_pairs_hook=object_pairs)
    except (ValueError, RecursionError) as exc:
        raise DSLValidationError("L1", "ERR_DSL_JSON", str(exc)) from exc
    schema_validate(entry)
    return entry


@lru_cache(maxsize=2)
def _schema(version: str) -> Draft202012Validator:
    spec = json.loads((CONFIGS / SCHEMAS[version]).read_text(encoding="utf-8"))
    Draft202012Validator.check_schema(spec)
    return Draft202012Validator(spec)


def schema_validate(record: dict) -> None:
    version = record.get("schema_version") if isinstance(record, dict) else None
    if not isinstance(version, str) or version not in SCHEMAS:
        raise DSLValidationError(
            "L1", "ERR_DSL_SCHEMA_VERSION", "Unsupported GEO-DSL schema version."
        )
    pending = [(record, 0)]
    nodes = 0
    while pending:
        value, depth = pending.pop()
        nodes += 1
        if depth > 32 or nodes > 4096:
            raise DSLValidationError(
                "L2", "ERR_DSL_AST_LIMIT", "JSON tree limit exceeded."
            )
        if isinstance(value, float) and not isfinite(value):
            raise DSLValidationError(
                "L1", "ERR_DSL_NONFINITE", "Nonfinite numeric value."
            )
        if isinstance(value, dict):
            if SEPARATE.intersection(value):
                raise DSLValidationError(
                    "L1",
                    "ERR_DSL_LAYER_MIXED",
                    "Evidence and approvals use separate records.",
                )
            pending.extend((item, depth + 1) for item in value.values())
        elif isinstance(value, (list, tuple)):
            pending.extend((item, depth + 1) for item in value)
    error = next(_schema(version).iter_errors(record), None)
    if error:
        path = "/".join(map(str, error.absolute_path))
        raise DSLValidationError("L1", "ERR_DSL_SCHEMA", f"{path}: {error.validator}")


def validate_definition(
    record: dict,
    *,
    operation_ids: list[str],
    operations: dict[str, Operation],
    fields: dict[str, FieldSpec] | None = None,
) -> None:
    schema_validate(record)
    conditions = record["conditions"]
    validate_predicates(
        conditions["applicable_all"] + conditions["exclusion_any"],
        field_registry() if fields is None else fields,
    )
    if (
        not operation_ids
        or len(set(operation_ids)) != len(operation_ids)
        or any(
            key not in operations
            or operations[key].parent_strategy_id != record["strategy_id"]
            for key in operation_ids
        )
    ):
        raise DSLValidationError(
            "L2", "ERR_DSL_OPERATION_REFERENCE", record["strategy_id"]
        )
    facts = record["fact_requirements"]
    if facts["requires_new_facts"] != bool(facts["required_fact_types"]) or (
        facts["requires_new_facts"] == (facts["min_source_tier"] == "NONE")
    ):
        raise DSLValidationError(
            "L2", "ERR_DSL_FACT_REQUIREMENT", record["strategy_id"]
        )
    flags = record["model_attributes"]
    program = record["execution_program"]
    hard = record["hard_constraints"]
    if (
        flags["is_noop"] != (record["strategy_id"] == "STR_CORE_0018")
        or (
            flags["is_noop"]
            and (
                program["primitives"] != ["NO_OP"]
                or program["edit_scope"] != "none"
                or hard["max_edit_ratio"]
                or hard["max_shrink_ratio"]
                or flags["edit_cost"]
            )
        )
        or (
            flags["is_technical_only"]
            and (
                program["edit_scope"] != "technical_metadata" or hard["max_edit_ratio"]
            )
        )
    ):
        raise DSLValidationError("L4", "ERR_DSL_PROTECTION", record["strategy_id"])
