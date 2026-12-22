import json
from copy import deepcopy
from uuid import uuid4

import pytest
from jsonschema import ValidationError as SchemaError
from pydantic import ValidationError

from geo.application.content_errors import ContentError
from geo.decision.plan_builder import ROUTES, block_map, validate_selection
from geo.decision.plan_models import Override, PlanStep, validate_wire
from geo.document_processing.ir import parse_document
from geo.shared.contracts.enums import ActionType
from geo.shared.contracts.v1 import OptimizationPlan


@pytest.fixture
def wire():
    return {
        "schema_version": "1.0",
        "plan_id": str(uuid4()),
        "trace_id": str(uuid4()),
        "snapshot_id": str(uuid4()),
        "action_mode": "ADJUST_ORG",
        "max_edit_ratio": 0.15,
        "immutable_block_ids": ["B1"],
        "authorized_fact_ids": [str(uuid4())],
        "ordered_steps": [
            {
                "step_order": 1,
                "strategy_id": "STR_CORE_0002",
                "target_block_ids": ["B0"],
                "instruction": "按结构组织首段摘要。",
            }
        ],
    }


def test_schema_round_trip_matches_v1(wire):
    plan = validate_wire(wire)
    assert plan.model_dump(mode="json", exclude_unset=True) == wire
    assert validate_wire(json.loads(plan.model_dump_json())) == plan
    OptimizationPlan.model_validate(wire)
    assert set(ROUTES) == set(ActionType) and len(ROUTES) == 13


@pytest.mark.parametrize(
    ("field", "value"),
    [
        ("trace_id", "invalid"),
        ("schema_version", 1),
        ("max_edit_ratio", float("nan")),
        ("max_edit_ratio", float("inf")),
        ("max_edit_ratio", -0.1),
        ("max_edit_ratio", 1.1),
        ("max_edit_ratio", "0.1"),
        ("action_mode", "UNDEFINED"),
        ("publication_eligible", True),
        ("immutable_block_ids", None),
        ("authorized_fact_ids", ["other-tenant"]),
    ],
)
def test_strict_wire_fields(wire, field, value):
    with pytest.raises((ValidationError, SchemaError)):
        validate_wire(wire | {field: value})


@pytest.mark.parametrize("field", ["immutable_block_ids", "authorized_fact_ids"])
def test_required_whitelist(wire, field):
    wire.pop(field)
    with pytest.raises(SchemaError):
        validate_wire(wire)


def test_steps_reject_noninteger_duplicate_and_out_of_order(wire):
    step = wire["ordered_steps"][0]
    for number in (True, 1.0, "1"):
        with pytest.raises(ValidationError):
            PlanStep.model_validate(step | {"step_order": number})
    for candidate in (
        [step, step],
        [step | {"step_order": 2}],
        [step | {"target_block_ids": ["B0", "B0"]}],
        [step | {"instruction": "", "executed": False}],
        [step, step | {"step_order": 2}],
    ):
        with pytest.raises((ValidationError, SchemaError)):
            validate_wire(wire | {"ordered_steps": candidate})


@pytest.mark.parametrize("mode", ["markdown", "html"])
def test_raw_dual_offsets_freeze_hierarchy(mode):
    text = (
        "# 冻结标题\r\n\r\n### 子节\r\n\r\n重复😀句。\r\n\r\n重复😀句。\n\n"
        "代码前。\n\n~~~py\nprint('x')\n~~~\n\n> 引用\n\n# 普通\n\n安全段落。"
        if mode == "markdown"
        else "<h1>说明</h1><p>测试😀a。</p><table><tr><td>资质</td></tr></table><p>测试😀a。</p>"
    )
    raw = text.encode()
    ir = parse_document(
        raw, mode, version_id=uuid4(), tenant_id=uuid4(), source_uri="mock:wp11"
    )
    protected = {
        str(b.block_id): {"frozen": b.normalized_text == "冻结标题"} for b in ir.blocks
    }
    result = block_map(ir, [{"block_id": k, **v} for k, v in protected.items()])
    seen = []
    for block in result:
        if block["byte_start"] is not None:
            raw_piece = raw[block["byte_start"] : block["byte_end"]].decode()
            assert raw_piece == text[block["codepoint_start"] : block["codepoint_end"]]
            if raw_piece.strip() in {"重复😀句。", "<p>测试😀a。</p>"}:
                seen.append((block["block_id"], block["byte_start"]))
    assert len(set(seen)) == 2
    assert all(
        b["access"] == "FROZEN"
        for b in result
        if b["block_type"] in {"CODE", "QUOTE", "TABLE"}
    )
    if mode == "html":
        assert all(b["access"] != "EDITABLE" for b in result)
    else:
        assert all(
            b["access"] == "FROZEN"
            for b in result
            if b["block_id"] in {k for k, _ in seen}
        )
        assert any(b["access"] == "EDITABLE" for b in result)


def test_order_requires_and_budget_are_independent_of_solver():
    def option(key, rank):
        return {
            "strategy_id": key,
            "rank": rank,
            "eligible": True,
            "edit": 600,
            "added": 20,
            "cost": 40,
        }

    a, b = "STR_CORE_0004", "STR_CORE_0014"
    report = {
        "selected_strategies": [a, b],
        "solver_inputs": [option(b, 1), option(a, 2)],
        "constraint_snapshot": {
            "requires": [[a, b]],
            "precedes": [],
            "excludes": [],
            "required": [],
        },
        "budget_snapshot": {"steps": 2, "edit": 1200, "added": 40, "cost": 80},
        "solver_status": "OPTIMAL",
    }
    validate_selection(report)
    for invalid in (
        report | {"selected_strategies": [b, a]},
        report | {"selected_strategies": [b]},
        report | {"solver_status": "UNKNOWN"},
        report | {"budget_snapshot": report["budget_snapshot"] | {"added": 39}},
        report
        | {
            "constraint_snapshot": report["constraint_snapshot"]
            | {"excludes": [[a, b]]}
        },
    ):
        with pytest.raises(ContentError):
            validate_selection(deepcopy(invalid))
    with pytest.raises(ValidationError):
        Override.model_validate({"added_chars": -1})
