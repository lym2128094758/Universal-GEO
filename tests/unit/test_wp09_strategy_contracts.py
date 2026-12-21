from collections import Counter
from copy import deepcopy
from datetime import UTC, datetime, timedelta
from itertools import product
from uuid import uuid4

import pytest
from pydantic import ValidationError

from geo.domain.state_machines import (
    StrategyLifecycle,
    TransitionEvidence,
    validate_transition,
)
from geo.shared.contracts.enums import EvidenceLevel
from geo.strategies.dsl_validator import (
    CONFIGS,
    parse_definition,
    schema_validate,
    validate_definition,
)
from geo.strategies.evidence import EvidenceKind, EvidenceReference, production_evidence
from geo.strategies.lifecycle import StrategyPolicy, freshness
from geo.strategies.loader import NO_OP, TECHNICAL, canonical_strategy_id, load_seed
from geo.strategies.operations import Operation, execute_operation
from geo.strategies.predicates import (
    DSLValidationError,
    Signal,
    Truth,
    conjunction,
    disjunction,
    evaluate,
    field_registry,
    negate,
)
from geo.strategies.relations import Relation, StrategyGraph


@pytest.fixture(scope="module")
def seeds():
    return load_seed()


def test_seed_source_inventory_and_noop(seeds):
    assert len(seeds.cards) == 18
    assert Counter(key[-1] for key in seeds.operations) == {
        "A": 18,
        "B": 18,
        "C": 18,
        "D": 6,
        "E": 2,
    }
    assert canonical_strategy_id("STR_18") == NO_OP
    assert {
        op.operation_id
        for op in seeds.operations.values()
        if op.implementation_status == "BYTE_IDENTITY"
    } == {"OP_18A"}
    original = "原稿⭐\n".encode()
    assert execute_operation(seeds.operations["OP_18A"], original) == original
    with pytest.raises(ValueError, match="UNAVAILABLE"):
        execute_operation(seeds.operations["OP_18C"], original)


def _validate(seeds, record, operations=None):
    validate_definition(
        record, operation_ids=operations or ["OP_01A"], operations=seeds.operations
    )


def test_five_frozen_examples_parse():
    import json

    rows = json.loads(
        (CONFIGS / "strategies" / "legacy_v1_examples.json").read_text(encoding="utf-8")
    )
    assert len(rows) == 5
    for row in rows:
        assert parse_definition(json.dumps(row)) == row


@pytest.mark.parametrize(
    ("path", "value", "level"),
    [
        ("strategy_id", "STR_01", "L1"),
        ("hard_constraints.respect_frozen_blocks", False, "L1"),
        ("hard_constraints.no_fact_mutation", False, "L1"),
        ("execution_program.edit_scope", "private_metadata", "L1"),
        ("hard_constraints.max_edit_ratio", float("nan"), "L1"),
        ("hard_constraints.max_shrink_ratio", float("inf"), "L1"),
        ("fact_requirements.min_source_tier", "Z", "L1"),
        ("mechanism_spec.live_citation_rate", 0.3, "L1"),
        (
            "conditions.applicable_all",
            [{"op": "GT", "field": "x_art.F_UNKNOWN_99", "value": 0.5}],
            "L2",
        ),
        (
            "conditions.applicable_all",
            [{"op": "GT", "field": "x_art.F_ART_02", "value": "教程"}],
            "L2",
        ),
        (
            "conditions.applicable_all",
            [{"op": "EQ", "field": "x_art.F_ART_08", "value": "0"}],
            "L2",
        ),
        (
            "conditions.applicable_all",
            [{"op": "EQ", "field": "x_art.F_ART_02", "value": "legal_clause"}],
            "L2",
        ),
        (
            "conditions.applicable_all",
            [{"op": "BETWEEN", "field": "x_art.F_ART_06", "value": [9, 1]}],
            "L2",
        ),
        (
            "conditions.applicable_all",
            [{"op": "IN", "field": "x_art.F_ART_06", "value": []}],
            "L2",
        ),
        ("model_attributes.is_noop", True, "L4"),
    ],
)
def test_dsl_independent_rejections(seeds, path, value, level):
    row = deepcopy(seeds.cards["STR_CORE_0001"]["definition"])
    current = row
    parts = path.split(".")
    for part in parts[:-1]:
        current = current[part]
    current[parts[-1]] = value
    with pytest.raises(DSLValidationError) as error:
        _validate(seeds, row)
    assert error.value.level == level


def test_unknown_feature_is_a_semantic_error(seeds):
    row = deepcopy(seeds.cards["STR_CORE_0001"]["definition"])
    row["conditions"]["applicable_all"] = [
        {"op": "GT", "field": "x_art.F_UNKNOWN_99", "value": 0.5}
    ]
    schema_validate(row)
    with pytest.raises(DSLValidationError) as err:
        _validate(seeds, row)
    assert err.value.code == "ERR_DSL_UNKNOWN_FEATURE"
    with pytest.raises(DSLValidationError, match="STR_CORE_0001"):
        _validate(seeds, seeds.cards["STR_CORE_0001"]["definition"], ["OP_11A"])
    with pytest.raises(DSLValidationError, match="STR_CORE_0001"):
        _validate(seeds, seeds.cards["STR_CORE_0001"]["definition"], ["OP_FAKE"])


def test_limits_duplicates_and_operation_guard(seeds):
    row = deepcopy(seeds.cards["STR_CORE_0001"]["definition"])
    node = {"op": "EQ", "field": "x_art.F_ART_08", "value": 0}
    for _ in range(13):
        node = {"op": "NOT", "child": node}
    row["conditions"]["applicable_all"] = [node]
    with pytest.raises(DSLValidationError) as err:
        _validate(seeds, row)
    assert err.value.code == "ERR_DSL_AST_LIMIT"
    leaf = {"op": "EQ", "field": "x_art.F_ART_08", "value": 0}
    row["conditions"]["applicable_all"] = [{"op": "AND", "children": [leaf] * 64}] * 3
    with pytest.raises(DSLValidationError) as err:
        _validate(seeds, row)
    assert err.value.code == "ERR_DSL_AST_LIMIT"
    with pytest.raises(DSLValidationError, match="Repeated key"):
        parse_definition(
            '{"schema_version":"geo_dsl_v1.0","schema_version":"geo_dsl_v1.1"}'
        )
    op = seeds.operations["OP_01A"].model_dump()
    with pytest.raises(ValidationError):
        Operation.model_validate(op | {"operation_id": "OP_99Z"})
    with pytest.raises(ValidationError):
        Operation.model_validate(op | {"parent_strategy_id": "STR_CORE_0002"})


def test_complete_truth_tables_and_missing_metadata():
    t, f, u = Truth.TRUE, Truth.FALSE, Truth.UNKNOWN
    assert [conjunction(list(pair)) for pair in product((t, f, u), repeat=2)] == [
        t,
        f,
        u,
        f,
        f,
        f,
        u,
        f,
        u,
    ]
    assert [disjunction(list(pair)) for pair in product((t, f, u), repeat=2)] == [
        t,
        t,
        t,
        t,
        f,
        u,
        t,
        u,
        u,
    ]
    assert [negate(value) for value in (t, f, u)] == [f, t, u]
    leaf = {"op": "GT", "field": "x_art.F_ART_07", "value": 0}
    node = {"op": "NOT", "child": leaf}
    for state in (
        "MISSING",
        "UNKNOWN",
        "ERROR",
        "MODEL_UNAVAILABLE",
        "NOT_APPLICABLE",
        "REVOKED",
    ):
        trace = []
        value = evaluate(
            node,
            {"x_art.F_ART_07": Signal(None, state, "fixture reason", "v", "scope")},
            field_registry(),
            trace,
        )
        assert value == u
        assert (trace[0].reason, trace[0].feature_version, trace[0].scope_key) == (
            "fixture reason",
            "v",
            "scope",
        )
    assert evaluate(node, {"x_art.F_ART_07": Signal(0)}, field_registry(), []) == t
    bool_leaf = {"op": "EQ", "field": "ctx.has_price", "value": False}
    assert (
        evaluate(bool_leaf, {"ctx.has_price": Signal(False)}, field_registry(), []) == t
    )


def test_graph_conditions_closure_and_special_action(seeds):
    g = seeds.graph
    assert len(g.stable_order()) == len(set(g.stable_order())) == 18
    a, b, c = "STR_CORE_0004", "STR_CORE_0014", "STR_CORE_0013"
    comp = {"query.intent_type": Signal("comparison")}
    other = {"query.intent_type": Signal("definition")}
    combo = g.combine([b], comp)
    assert f"MISSING_PREREQUISITE:{a}:{b}" in combo.issues
    assert {a, c} == g.prerequisites(b, comp)
    assert g.combine([b], other).issues == ()
    assert g.combine([b], {}).issues == (f"RELATION_CONTEXT_UNKNOWN:{a}:{b}",)
    assert g.combine([b, a, c], comp).order == (c, a, b)
    assert g.combine([TECHNICAL, NO_OP], {}).issues == ()
    for content in set(seeds.cards) - {TECHNICAL, NO_OP}:
        assert any(
            issue.startswith("CONFLICTS_WITH:")
            for issue in g.combine([NO_OP, content], other).issues
        )
    first, second = "STR_CORE_0001", "STR_CORE_0002"
    assert (
        g.combine([first, second], {"ctx.same_target_block": Signal(True)})
        .issues[0]
        .startswith("SOFT_CONFLICT")
    )
    assert (
        g.combine([first, second], {"ctx.same_target_block": Signal(False)}).issues
        == ()
    )


def test_graph_reports_cycle_and_bad_edges():
    edge = Relation(source="a", target="b", kind="REQUIRES")
    with pytest.raises(DSLValidationError, match="a -> b -> a"):
        StrategyGraph(
            {"a": 1, "b": 2}, (edge, Relation(source="b", target="a", kind="PRECEDES"))
        )
    for invalid in (
        Relation(source="a", target="a", kind="PRECEDES"),
        Relation(source="a", target="z", kind="PRECEDES"),
        Relation(source="a", target="b", kind="CONFLICTS_WITH"),
    ):
        with pytest.raises(DSLValidationError):
            StrategyGraph({"a": 1, "b": 2}, (edge, invalid))


def test_expiry_and_evidence_classes():
    now = datetime.now(UTC)
    expired = StrategyPolicy(
        1,
        now - timedelta(days=5),
        now,
        "fixture",
        last_verified_at=now - timedelta(days=4),
    )
    assert freshness(expired, now, None) == ("EXPIRED_AUTHORIZATION",)
    p = StrategyPolicy(
        2,
        now,
        now + timedelta(days=7),
        "fixture",
        suspension_reason="INSUFFICIENT_EVIDENCE",
    )
    reasons = freshness(p, now, None)
    assert "INSUFFICIENT_EVIDENCE" in reasons and "PROVEN_HARM" not in reasons
    for origin in (EvidenceKind.SIMULATED_RAG, EvidenceKind.COMBINATION_EXPERIMENT):
        item = EvidenceReference(
            "fixture",
            origin,
            "STR_CORE_0001",
            "1.0.0",
            "deepseek",
            now,
            uuid4(),
            uuid4(),
            EvidenceLevel.E4,
            True,
        )
        assert not production_evidence(
            (item,), "STR_CORE_0001", "1.0.0", "deepseek", now
        )
    state = StrategyLifecycle
    approval = TransitionEvidence(
        uuid4(), l1_result_id=uuid4(), l2_result_id=uuid4(), approval_id=uuid4()
    )
    assert (
        validate_transition(state.S13_DORMANT_ARCHIVE, state.S5_SIM_RAG_L2, approval)
        == state.S5_SIM_RAG_L2
    )
    with pytest.raises(ValueError, match="Invalid strategy transition"):
        validate_transition(state.S12_RETIRED_NEGATIVE, state.S5_SIM_RAG_L2, approval)
