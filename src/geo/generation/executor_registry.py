"""WP12 executor availability is independent of the WP09 catalogue."""

from dataclasses import dataclass

from geo.generation.patch_engine import fail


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


def inventory(registry_rows: list[dict]) -> list[ExecutorSpec]:
    return [
        IMPLEMENTED.get(op["operation_id"])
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


def resolve(slot: dict) -> ExecutorSpec:
    spec = IMPLEMENTED.get(slot["operation_id"])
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
