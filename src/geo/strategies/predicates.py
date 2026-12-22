"""Typed, bounded GEO-DSL predicates and Strong Kleene evaluation."""

from collections.abc import Mapping
from dataclasses import dataclass
from enum import StrEnum
from math import isfinite
from operator import eq, ge, gt, le, lt, ne

from geo.features.manifest import manifest

ORDERED = {"LT", "LE", "GT", "GE", "BETWEEN"}
MEMBERSHIP = {"IN", "NOT_IN"}
COMPARE = {"EQ": eq, "NE": ne, "GT": gt, "GE": ge, "LT": lt, "LE": le}
BOOLEAN_FIELDS = (
    "existing_conclusion",
    "protected_lead",
    "protected_genre",
    "has_structured_summary",
    "high_traffic",
    "uncovered_subquery",
    "has_definition",
    "has_price",
    "unique_fact_gap",
    "requires_boundary",
    "terminology_conflict",
    "superseded_conflict",
    "disputed_facts",
    "protected_heading",
    "same_target_block",
)
INTENTS = {
    "definition",
    "comparison",
    "howto",
    "troubleshooting",
    "review",
    "information",
    "other",
}


class DSLValidationError(ValueError):
    def __init__(self, level: str, code: str, detail: str):
        self.level, self.code = level, code
        super().__init__(detail)


class Truth(StrEnum):
    TRUE = "TRUE"
    FALSE = "FALSE"
    UNKNOWN = "UNKNOWN"


def conjunction(values: list[Truth]) -> Truth:
    if Truth.FALSE in values:
        return Truth.FALSE
    return Truth.UNKNOWN if Truth.UNKNOWN in values else Truth.TRUE


def disjunction(values: list[Truth]) -> Truth:
    if Truth.TRUE in values:
        return Truth.TRUE
    return Truth.UNKNOWN if Truth.UNKNOWN in values else Truth.FALSE


def negate(value: Truth) -> Truth:
    return {
        Truth.FALSE: Truth.TRUE,
        Truth.TRUE: Truth.FALSE,
        Truth.UNKNOWN: Truth.UNKNOWN,
    }[value]


@dataclass(frozen=True)
class FieldSpec:
    kind: str
    choices: tuple[str, ...] = ()
    feature_id: str | None = None
    component: str | None = None

    def accepts(self, value: object) -> bool:
        if self.kind == "boolean":
            return isinstance(value, bool)
        if self.kind == "category":
            return isinstance(value, str) and value in self.choices
        if self.kind == "binary":
            return type(value) is int and value in (0, 1)
        if self.kind == "count":
            return type(value) is int and value >= 0
        return type(value) in (float, int) and (
            not isinstance(value, float) or isfinite(value)
        )


def field_registry() -> dict[str, FieldSpec]:
    result = {f"ctx.{name}": FieldSpec("boolean") for name in BOOLEAN_FIELDS}
    result["query.intent_type"] = FieldSpec("category", tuple(sorted(INTENTS)))
    result["ctx.char_count"] = result["x_art.char_count"] = FieldSpec("count")
    for row in manifest()["features"]:
        key = row["feature_id"]
        if key == "F_EV_DIR":
            for component, direction in zip(
                row["components"], row["component_directions"], strict=True
            ):
                group = "e_dir" if direction else "e_ctx"
                result[f"{group}.{component}"] = FieldSpec(
                    "number", feature_id=key, component=component
                )
        else:
            group = "x_ax" if key.startswith("F_AX_") else row["feature_group"]
            kind = "category" if row["data_type"] == "categorical" else row["data_type"]
            result[f"{group}.{key}"] = FieldSpec(
                kind, tuple(row.get("categories", ())), key
            )
    return result


def validate_predicates(roots: list[dict], fields: Mapping[str, FieldSpec]) -> None:
    pending = [(node, 1) for node in roots]
    count = 0
    while pending:
        node, depth = pending.pop()
        count += 1
        if depth > 12 or count > 128:
            raise DSLValidationError(
                "L2", "ERR_DSL_AST_LIMIT", "Predicate limit exceeded."
            )
        if not isinstance(node, dict) or not isinstance(node.get("op"), str):
            raise DSLValidationError(
                "L2", "ERR_DSL_PREDICATE", "Malformed predicate node."
            )
        op = node["op"]
        if op in {"AND", "OR"}:
            if (
                node.keys() != {"op", "children"}
                or not isinstance(node["children"], list)
                or not 1 <= len(node["children"]) <= 64
            ):
                raise DSLValidationError(
                    "L2", "ERR_DSL_PREDICATE", "Invalid logical group."
                )
            pending.extend((child, depth + 1) for child in node["children"])
        elif op == "NOT":
            if node.keys() != {"op", "child"}:
                raise DSLValidationError(
                    "L2", "ERR_DSL_PREDICATE", "NOT requires exactly one child."
                )
            pending.append((node["child"], depth + 1))
        else:
            if (
                node.keys() != {"op", "field", "value"}
                or not isinstance(node["field"], str)
                or op not in COMPARE.keys() | MEMBERSHIP | {"BETWEEN"}
            ):
                raise DSLValidationError(
                    "L2", "ERR_DSL_PREDICATE", "Invalid comparison."
                )
            field, value = node["field"], node["value"]
            if field not in fields:
                raise DSLValidationError("L2", "ERR_DSL_UNKNOWN_FEATURE", field)
            spec = fields[field]
            if op in ORDERED and spec.kind not in {"number", "count", "binary"}:
                raise DSLValidationError("L2", "ERR_DSL_OPERATOR_TYPE", field)
            if op in MEMBERSHIP or op == "BETWEEN":
                if (
                    not isinstance(value, list)
                    or not 1 <= len(value) <= 64
                    or not all(map(spec.accepts, value))
                ):
                    raise DSLValidationError("L2", "ERR_DSL_OPERAND_TYPE", field)
                if op == "BETWEEN" and (len(value) != 2 or value[0] > value[1]):
                    raise DSLValidationError("L2", "ERR_DSL_BOUNDS", field)
            elif not spec.accepts(value):
                raise DSLValidationError("L2", "ERR_DSL_OPERAND_TYPE", field)


@dataclass(frozen=True)
class Signal:
    value: object
    status: str = "AVAILABLE"
    reason: str | None = None
    feature_version: str | None = None
    scope_key: str | None = None


@dataclass(frozen=True)
class ConditionResult:
    field: str
    operator: str
    truth: Truth
    reason: str | None
    feature_version: str | None
    scope_key: str | None
    value: object = None
    expected: object = None


def evaluate(
    node: dict,
    signals: Mapping[str, Signal],
    fields: Mapping[str, FieldSpec],
    trace: list[ConditionResult],
) -> Truth:
    op = node["op"]
    if op in {"AND", "OR"}:
        values = [evaluate(child, signals, fields, trace) for child in node["children"]]
        return conjunction(values) if op == "AND" else disjunction(values)
    if op == "NOT":
        return negate(evaluate(node["child"], signals, fields, trace))
    field, target = node["field"], node["value"]
    spec = fields[field]
    signal = signals.get(field, Signal(None, "MISSING", "FIELD_NOT_SUPPLIED"))
    if signal.status != "AVAILABLE" or not spec.accepts(signal.value):
        result, reason = (
            Truth.UNKNOWN,
            signal.reason
            or (
                signal.status if signal.status != "AVAILABLE" else "VALUE_TYPE_MISMATCH"
            ),
        )
    else:
        value = signal.value
        if op == "BETWEEN":
            matched = target[0] <= value <= target[1]
        elif op in MEMBERSHIP:
            matched = (value in target) == (op == "IN")
        else:
            matched = COMPARE[op](value, target)
        result, reason = (Truth.TRUE if matched else Truth.FALSE), None
    trace.append(
        ConditionResult(
            field,
            op,
            result,
            reason,
            signal.feature_version,
            signal.scope_key,
            signal.value if result != Truth.UNKNOWN else None,
            target,
        )
    )
    return result
