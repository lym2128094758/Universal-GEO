"""Read and validate the reproducible WP09 seed bundle."""

import json
import re
from dataclasses import dataclass
from pathlib import Path

from pydantic import ValidationError

from geo.strategies.dsl_validator import CONFIGS, validate_definition
from geo.strategies.operations import Operation
from geo.strategies.predicates import DSLValidationError
from geo.strategies.relations import Relation, StrategyGraph

BASELINE_IDS = tuple(f"STR_CORE_{n:04}" for n in range(1, 19))
NO_OP = "STR_CORE_0018"
TECHNICAL = "STR_CORE_0016"
LEGACY_IDS = {f"STR_{i:02}": canonical for i, canonical in enumerate(BASELINE_IDS, 1)}
OP_SCOPES = frozenset(
    {
        "决策门控",
        "全文非冻结块",
        "全文核验",
        "全文只读",
        "诊断层",
        "知识层",
        "faq_item",
        "global_lexical",
        "headings_only",
        "lead_paragraph",
        "metadata_and_headings",
        "none",
        "paragraph",
        "section_insert",
        "table",
        "table_and_lead",
        "table_insert",
        "tail_section",
        "target_paragraphs",
        "technical_metadata",
    }
)


def canonical_strategy_id(identifier: str) -> str:
    key = LEGACY_IDS.get(identifier, identifier)
    if re.fullmatch(r"STR_(CORE|DISC)_[0-9]{4}", key) is None:
        raise DSLValidationError("L1", "ERR_DSL_ID_PATTERN", identifier)
    return key


@dataclass(frozen=True)
class SeedBundle:
    cards: dict[str, dict]
    operations: dict[str, Operation]
    graph: StrategyGraph


def load_seed(root: Path = CONFIGS) -> SeedBundle:
    seed = root / "strategies"

    def read(path: Path):
        return json.loads(path.read_text(encoding="utf-8"))

    raw_operations = read(root / "operations" / "operations_v1.json")
    try:
        ops = {
            item.operation_id: item
            for item in map(Operation.model_validate, raw_operations)
        }
    except ValidationError as exc:
        raise DSLValidationError("L2", "ERR_OPERATION_CONTRACT", str(exc)) from exc
    inventory = read(seed / "source_inventory_v1.json")
    if (
        len(ops) != len(raw_operations)
        or len(ops) != 62
        or any(
            set(items) != ops.keys() or len(items) != len(ops)
            for items in inventory.values()
        )
        or any(op.target_scope not in OP_SCOPES for op in ops.values())
    ):
        raise DSLValidationError(
            "L2", "ERR_OPERATION_INVENTORY", "Operation inventory disagrees."
        )
    cards = {}
    used_ops = set()
    for key in BASELINE_IDS:
        card = read(seed / f"{key}.json")
        definition, meta, evidence = (
            card[name] for name in ("definition", "metadata", "research_evidence")
        )
        if (
            definition["strategy_id"] != key
            or canonical_strategy_id(meta["historical_id"]) != key
        ):
            raise DSLValidationError("L2", "ERR_STRATEGY_ID_BINDING", key)
        validate_definition(
            definition, operation_ids=meta["operation_ids"], operations=ops
        )
        if set(meta["operation_ids"]) != {
            oid for oid, op in ops.items() if op.parent_strategy_id == key
        }:
            raise DSLValidationError("L2", "ERR_OPERATION_PARENT", key)
        used_ops.update(meta["operation_ids"])
        if (
            evidence["project_effect_verified"] is not False
            or evidence["project_evidence_level"] is not None
        ):
            raise DSLValidationError("L4", "ERR_EXTERNAL_EVIDENCE_PROMOTION", key)
        cards[key] = card
    if used_ops != ops.keys():
        raise DSLValidationError(
            "L2", "ERR_OPERATION_INVENTORY", "An operation has no parent card."
        )
    edges = tuple(map(Relation.model_validate, read(seed / "relations_v1.json")))
    nodes = {
        key: card["definition"]["graph_relations"]["precedence_rank"]
        for key, card in cards.items()
    }
    graph = StrategyGraph(nodes, edges)
    for key, card in cards.items():
        relations = card["definition"]["graph_relations"]
        peers = {
            edge.target if edge.source == key else edge.source
            for edge in edges
            if edge.kind == "CONFLICTS_WITH" and key in {edge.source, edge.target}
        }
        dependencies = {
            edge.source
            for edge in edges
            if edge.kind == "REQUIRES" and edge.target == key and edge.condition is None
        }
        if peers != set(relations["conflicts_with"]) or dependencies != set(
            relations["requires_prior"]
        ):
            raise DSLValidationError("L3", "ERR_GRAPH_PROJECTION", key)
        if key == NO_OP and peers != set(BASELINE_IDS) - {NO_OP, TECHNICAL}:
            raise DSLValidationError("L4", "ERR_NO_OP_CONFLICT", key)
    return SeedBundle(cards, ops, graph)
