"""WP12 executor availability is independent of the WP09 catalogue."""

from dataclasses import dataclass

from geo.document_processing.audience_layout import OPERATION, OPERATION_VERSION, POLICY
from geo.generation import exec001_source, open_slots
from geo.generation.patch_engine import fail
from geo.generation.semantic_templates import (
    BY_OPERATION,
)
from geo.generation.semantic_templates import PROFILES as SEMANTIC_PROFILES


@dataclass(frozen=True)
class ExecutorSpec:
    operation_id: str
    operation_version: str
    executor_id: str
    executor_version: str
    executor_type: str
    supported_actions: tuple[str, ...]
    supported_block_types: tuple[str, ...]
    required_inputs: tuple[str, ...]
    required_fact_types: tuple[str, ...]
    requires_llm: bool
    supports_offline: bool
    supports_production: bool = False

    @property
    def availability_status(self) -> str:
        return self.executor_type if self.supports_offline else "DEFINITION_ONLY"


IMPLEMENTED = {
    "OP_02B": ExecutorSpec(
        "OP_02B",
        "1.0.0",
        "wp12-mock-slot",
        "1.0.0",
        "ISOLATED_MOCK",
        ("replace",),
        ("PARAGRAPH",),
        ("versioned_document",),
        (),
        True,
        True,
    ),
    "OP_18A": ExecutorSpec(
        "OP_18A",
        "1.0.0",
        "wp09-byte-identity",
        "1.0.0",
        "BYTE_IDENTITY",
        (),
        (),
        ("versioned_document",),
        (),
        False,
        True,
    ),
}
IMPLEMENTED["OP_09A"] = ExecutorSpec(
    "OP_09A",
    "1.0.0",
    "wp12-verified-brand-alias",
    "1.0.0",
    "DETERMINISTIC_PROGRAM",
    ("replace",),
    ("TITLE", "HEADING"),
    ("versioned_document", "project_brand_and_source_alias"),
    (),
    False,
    True,
)
for code, kind in (("OP_07B", "temporal_metadata"), ("OP_08B", "source_citation")):
    IMPLEMENTED[code] = ExecutorSpec(
        code,
        "1.0.0",
        "wp12b2-verbatim-evidence",
        "1.0.0",
        "DETERMINISTIC_PROGRAM",
        ("replace",),
        ("PARAGRAPH",),
        ("versioned_document", kind),
        (kind,),
        False,
        True,
    )
for technical in ("OP_16A", "OP_16B", "OP_16C", "OP_16D"):
    IMPLEMENTED[technical] = ExecutorSpec(
        technical,
        "1.0.0",
        "wp12-ax-work-order",
        "1.0.0",
        "TECHNICAL_TICKET",
        (),
        (),
        ("approved_ax_plan",),
        (),
        False,
        True,
    )
for operation_id, block_types in (
    ("OP_01A", ("PARAGRAPH",)),
    ("OP_01C", ("PARAGRAPH",)),
    ("OP_09C", ("TITLE", "HEADING")),
    ("OP_10A", ("PARAGRAPH",)),
):
    IMPLEMENTED[operation_id] = ExecutorSpec(
        operation_id,
        "1.0.0",
        "wp12-mock-slot",
        "1.0.0",
        "MOCK_INTERFACE_ONLY",
        ("replace",),
        block_types,
        ("versioned_document", "app_owned_mock_fixture"),
        (),
        True,
        True,
    )


def inventory(registry_rows: list[dict]) -> list[ExecutorSpec]:
    return [
        exec001_spec(op["operation_id"])
        if op["operation_id"] in exec001_source.OPERATIONS
        else IMPLEMENTED.get(op["operation_id"])
        or ExecutorSpec(
            op["operation_id"],
            op["operation_version"],
            "unimplemented",
            "0.0.0",
            "UNAVAILABLE",
            (),
            (),
            tuple(op["required_inputs"]),
            tuple(key for key in op["required_inputs"] if key != "versioned_document"),
            False,
            False,
        )
        for op in registry_rows
    ]


def exec001_spec(code: str) -> ExecutorSpec:
    required = ("condition_spec",) if code in exec001_source.NUMERIC_OPERATIONS else ()
    return ExecutorSpec(
        code,
        exec001_source.VERSION,
        exec001_source.PROFILE,
        exec001_source.VERSION,
        "DETERMINISTIC_PROGRAM",
        ("replace",),
        ("PARAGRAPH",),
        ("versioned_document", *required),
        required,
        False,
        True,
    )


def resolve(slot: dict) -> ExecutorSpec:
    if (
        slot["operation_id"] == OPERATION
        and slot["parameter_values"].get("profile") == POLICY
    ):
        if slot["operation_version"] != OPERATION_VERSION or slot["allowed_fact_ids"]:
            raise fail(
                "ERR_GENERATION_OPERATION_UNAVAILABLE",
                "Invalid isolated operation contract.",
            )
        return ExecutorSpec(
            OPERATION,
            OPERATION_VERSION,
            POLICY,
            "1.0.0",
            "DETERMINISTIC_PROGRAM",
            ("replace",),
            ("PARAGRAPH",),
            ("versioned_document",),
            (),
            False,
            True,
        )
    code = slot["operation_id"]
    profile = slot.get("parameter_values", {}).get("profile")
    if profile == open_slots.PROFILE:
        recipe = open_slots.RECIPES.get(slot["strategy_id"])
        if (
            recipe is None
            or recipe.operation != code
            or slot["operation_version"] != open_slots.VERSION
            or slot["kind"] != recipe.kind
            or len(slot["allowed_fact_ids"]) != (1 if recipe.fact_type else 0)
        ):
            raise fail(
                "ERR_GENERATION_OPERATION_UNAVAILABLE", "Invalid open semantic recipe."
            )
        return ExecutorSpec(
            code,
            open_slots.VERSION,
            open_slots.PROFILE,
            open_slots.VERSION,
            "OPEN_SEMANTIC_CONTROLLED",
            (recipe.action,),
            recipe.types,
            ("versioned_document",) + ((recipe.fact_type,) if recipe.fact_type else ()),
            (recipe.fact_type,) if recipe.fact_type else (),
            True,
            True,
        )
    if profile == exec001_source.PROFILE:
        admitted = (
            slot["strategy_id"] == exec001_source.SUMMARY
            and code == exec001_source.OPS[exec001_source.SUMMARY]
        ) or (
            slot["strategy_id"] == exec001_source.NUMERIC
            and code in exec001_source.NUMERIC_OPERATIONS
        )
        if (
            not admitted
            or slot["operation_version"] != exec001_source.VERSION
            or len(slot["allowed_fact_ids"])
            != int(slot["strategy_id"] == exec001_source.NUMERIC)
        ):
            raise fail(
                "ERR_GENERATION_OPERATION_UNAVAILABLE", "Invalid source program."
            )
        return exec001_spec(code)
    if code in BY_OPERATION and profile in SEMANTIC_PROFILES:
        version = SEMANTIC_PROFILES[profile]
        if (
            slot["operation_version"] != version
            or slot["strategy_id"] != BY_OPERATION[code]
            or slot["allowed_fact_ids"]
        ):
            raise fail(
                "ERR_GENERATION_OPERATION_UNAVAILABLE", "Invalid semantic template."
            )
        return ExecutorSpec(
            code,
            version,
            profile,
            version,
            "SEMANTIC_CONTROLLED",
            ("replace",),
            ("PARAGRAPH",),
            ("versioned_source_span",),
            (),
            True,
            True,
        )
    spec = IMPLEMENTED.get(code)
    if (
        spec is None
        or spec.operation_version != slot["operation_version"]
        or not spec.supports_offline
    ):
        raise fail(
            "ERR_GENERATION_OPERATION_UNAVAILABLE",
            "This operation has no isolated executor.",
        )
    return spec
