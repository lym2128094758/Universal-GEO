"""Compile immutable WP10 selections into bounded, versioned article slots."""

import re
from collections import defaultdict
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha256
from uuid import UUID

from jsonschema import ValidationError as SchemaError
from pydantic import ValidationError
from sqlalchemy import text
from sqlalchemy.engine import Connection

from geo.application.article_diagnosis import facts_at
from geo.application.content_errors import ContentError
from geo.decision.models import DecisionRequest
from geo.decision.open_research import isolated as isolated_open
from geo.decision.plan_models import BoundSlot, WirePlan, digest, validate_wire
from geo.decision.scheme_zero import _fact_context, _verified_document, authorize_replay
from geo.decision.solver_cpsat import stable_order
from geo.document_processing.audience_layout import INSTRUCTION as AUDIENCE_INSTRUCTION
from geo.document_processing.audience_layout import OPERATION as AUDIENCE_OPERATION
from geo.document_processing.audience_layout import (
    OPERATION_VERSION as AUDIENCE_OPERATION_VERSION,
)
from geo.document_processing.audience_layout import POLICY as AUDIENCE_POLICY
from geo.document_processing.audience_layout import STRATEGY as AUDIENCE_STRATEGY
from geo.document_processing.audience_layout import structure_audience
from geo.document_processing.ir import DocumentIR, parse_document
from geo.generation import exec001_source, open_slots
from geo.generation.patch_engine import measure
from geo.generation.semantic_templates import PROFILES as SEMANTIC_PROFILES
from geo.generation.semantic_templates import TEMPLATES as SEMANTIC_TEMPLATES
from geo.generation.semantic_templates import variants
from geo.infrastructure.db.repos.article_repo import get_article
from geo.infrastructure.db.repos.decision_repo import experiment_grant, load_snapshot
from geo.infrastructure.db.repos.retention_repo import raw_record, read_verified
from geo.infrastructure.db.repos.strategy_repo import (
    catalog,
    operations_for,
    read_policy,
)
from geo.infrastructure.db.repos.workflow_source import workflow_root, workflow_version
from geo.infrastructure.storage.object_store import ObjectStore, StorageError
from geo.shared.contracts.enums import ActionType
from geo.strategies.lifecycle import freshness
from geo.strategies.loader import TECHNICAL

RULESET = "wp11-frozen-slots-1"
ROUTES = {
    ActionType.HOLD_PUBLISH: "BLOCK_PUBLICATION",
    ActionType.REJECT_UNRECOVERABLE: "BLOCK_SOURCE",
    ActionType.AX_FIX_ONLY: "TECHNICAL_TICKET",
    ActionType.REQUEST_MISSING_FACTS: "FACT_REQUEST",
    ActionType.NO_OP: "PRESERVE_ORIGINAL",
    ActionType.RETARGET_TOPIC: "MANUAL_REVIEW",
    ActionType.SPLIT_ARTICLES: "MANUAL_REVIEW",
    ActionType.CHANGE_FORMAT: "MANUAL_REVIEW",
    ActionType.FULL_RESTRUCTURE: "MANUAL_REVIEW",
    ActionType.INJECT_FACTS: "BOUNDED_SLOTS",
    ActionType.ADJUST_ORG: "BOUNDED_SLOTS",
    ActionType.MICRO_EDIT: "BOUNDED_SLOTS",
    ActionType.MERGE_AND_DERIVE: "DERIVATION_REVIEW",
}
# A registry entry is a recipe candidate, never an implicit call to every operation
# defined under the strategy. Other operations await an approved selection rule.
RECIPES = {
    "STR_CORE_0001": ("OP_01A", "lead_replace", "提炼原文已有结论，保留适用条件。"),
    "STR_CORE_0002": ("OP_02B", "lead_replace", "在首段组织结构化摘要，仅概括原文。"),
    "STR_CORE_0004": ("OP_04A", "insert_after", "在目标段后放置闭卷参数表。"),
    "STR_CORE_0007": ("OP_07B", "replace", "仅绑定获授权的时间口径。"),
    "STR_CORE_0008": ("OP_08B", "replace", "仅补入获授权的出处信息。"),
    "STR_CORE_0009": ("OP_09A", "heading_replace", "保留原有实体，核对已登记全称。"),
    "STR_CORE_0010": ("OP_10A", "replace", "仅明确已有且可证实的段落实体。"),
    "STR_CORE_0013": ("OP_13B", "replace", "仅在目标段绑定获授权的数值与条件。"),
    "STR_CORE_0014": ("OP_14A", "insert_after", "仅附上经授权的适用边界。"),
}
ACTIVE_BLOCK_TYPES = {"PARAGRAPH", "HEADING", "TITLE"}
STRUCTURAL_TYPES = {
    "TABLE",
    "TABLE_ROW",
    "TABLE_CELL",
    "CODE",
    "QUOTE",
    "REFERENCE",
    "IMAGE_CAPTION",
}
FROZEN_CONTENT = re.compile(
    r"免责声明|资质|证书编号|备案编号|招聘声明|(?:报价|收费|价格|售价|金额).{0,12}\d"
)
PRESERVE_TOKENS = re.compile(
    r"[A-Za-z]+[-_][A-Za-z0-9]+|\d+(?:\.\d+)?(?:\s*[A-Za-z%℃°]+)?"
)


def blocked(code: str, message: str) -> ContentError:
    return ContentError(409, code, message)


@dataclass(frozen=True)
class PlanSource:
    report: dict
    blocks: list[dict]
    fact_refs: dict[str, dict]
    strategy_definitions: dict[str, dict]
    operations: dict[str, dict]
    original_chars: int
    original_bytes: int
    content_sha256: str
    protected_tokens: dict[str, list[str]]
    exec001_proofs: dict | None = None
    continuation_original: UUID | None = None


def block_map(ir: DocumentIR, wp10_blocks: list[dict]) -> list[dict]:
    """Build exact offsets from source order. Never locate a block by text search."""
    known = {b["block_id"]: b for b in wp10_blocks}
    frozen = {
        str(block.block_id)
        for block in ir.blocks
        if known[str(block.block_id)]["frozen"]
        or block.block_type in STRUCTURAL_TYPES
        or FROZEN_CONTENT.search(block.normalized_text)
    }
    by_id = {str(block.block_id): block for block in ir.blocks}
    # A frozen heading protects its whole subtree. Parents containing a freeze
    # cannot be replaced or deleted as containers.
    frozen_headings = {
        key for key in frozen if by_id[key].block_type in {"HEADING", "TITLE"}
    }
    parents_of_freezes = set()
    for key, block in by_id.items():
        parent = block.parent_block_id
        while parent:
            parent_key = str(parent)
            if parent_key in frozen_headings:
                frozen.add(key)
            if key in frozen:
                parents_of_freezes.add(parent_key)
            parent = by_id[parent_key].parent_block_id
    spans = [
        (b.source_byte_start, b.source_byte_end)
        for key, b in by_id.items()
        if key in frozen and b.source_byte_start is not None
    ]
    result = []
    for key, block in by_id.items():
        start, end = block.source_byte_start, block.source_byte_end
        overlaps = start is not None and any(
            start < hi and end > lo for lo, hi in spans
        )
        access = (
            "FROZEN"
            if key in frozen or overlaps
            else "READ_ONLY"
            if (
                key in parents_of_freezes
                or ir.input_format == "html"
                or ir.parser_version == "wp08-ir-3"
                or block.block_type not in ACTIVE_BLOCK_TYPES
                or start is None
            )
            else "EDITABLE"
        )
        adjacent = start is not None and any(lo <= end <= hi for lo, hi in spans)
        result.append(
            {
                "block_id": key,
                "block_type": block.block_type,
                "parent_block_id": str(block.parent_block_id)
                if block.parent_block_id
                else None,
                "byte_start": start,
                "byte_end": end,
                "codepoint_start": block.source_start,
                "codepoint_end": block.source_end,
                "sha256": block.content_sha256,
                "access": access,
                "insertion_after": (
                    access == "EDITABLE"
                    and not adjacent
                    and block.block_type == "PARAGRAPH"
                ),
                "read_only_context": access != "EDITABLE",
            }
        )
    return result


def _fact_refs(
    db: Connection,
    store: ObjectStore,
    report: dict,
    original: str,
    at: datetime,
    *,
    for_review: bool,
) -> dict[str, dict]:
    project = UUID(report["project_id"])
    decision_at = datetime.fromisoformat(report["decision_timestamp"])
    _, disputed, _ = _fact_context(db, project, at, original)
    ids = set(report["authorized_fact_ids"])
    if disputed and (
        ids
        or report["action"]
        in {"NO_OP", "ADJUST_ORG", "MICRO_EDIT", "INJECT_FACTS", "FULL_RESTRUCTURE"}
    ):
        raise blocked(
            "ERR_PLAN_FACT_CONFLICT", "A relevant fact conflict is unresolved."
        )
    if not ids:
        return {}
    current = {
        str(row["claim_id"]): row
        for row in facts_at(db, project, at)
        if str(row["claim_id"]) in ids
    }
    if for_review:
        # Serialize review with WP06 material revocation and exact fact revision.
        db.execute(
            text("""
                SELECT f.claim_id FROM geo_core.factual_claims f
                JOIN geo_core.client_materials m ON m.material_id=f.source_material_id
                    AND m.tenant_id=f.tenant_id AND m.project_id=f.project_id
                WHERE f.project_id=:project AND f.claim_id=ANY(CAST(:ids AS uuid[]))
                ORDER BY f.claim_id FOR SHARE OF f,m
            """),
            {"project": project, "ids": sorted(ids)},
        ).all()
        check_at = db.scalar(text("SELECT clock_timestamp()"))
        current = {
            str(row["claim_id"]): row
            for row in facts_at(db, project, check_at)
            if str(row["claim_id"]) in ids
        }
        _, disputed, _ = _fact_context(db, project, check_at, original)
        if disputed:
            raise blocked(
                "ERR_PLAN_FACT_CONFLICT", "A relevant fact conflict is unresolved."
            )
    historical = {str(row["claim_id"]) for row in facts_at(db, project, decision_at)}
    if not ids <= historical or ids != current.keys():
        raise blocked(
            "ERR_PLAN_FACT_UNAVAILABLE", "Authorized facts must be refreshed."
        )
    active = set(
        db.scalars(
            text("""
                SELECT f.claim_id::text FROM geo_core.factual_claims f
                JOIN geo_core.client_materials m ON m.material_id=f.source_material_id
                   AND m.tenant_id=f.tenant_id AND m.project_id=f.project_id
                JOIN geo_core.article_versions v ON v.version_id=m.article_version_id AND v.tenant_id=m.tenant_id
                JOIN geo_core.source_articles a ON a.source_article_id=v.source_article_id AND a.tenant_id=v.tenant_id
                WHERE f.project_id=:project AND a.portfolio_id=:project
                  AND f.claim_id=ANY(CAST(:ids AS uuid[])) AND f.claim_status='ACTIVE'
                  AND v.origin_type='human_original' AND f.source_tier IN ('A','B')
            """),
            {"project": project, "ids": sorted(ids)},
        )
    )
    if ids != active:
        raise blocked(
            "ERR_PLAN_FACT_UNAVAILABLE", "Approved original evidence is required."
        )
    origins = {}
    for row in current.values():
        identifier = row["article_version_id"]
        if identifier not in origins:
            evidence = raw_record(db, identifier)
            if evidence is None or evidence.raw_object_uri != row["raw_object_uri"]:
                raise blocked(
                    "ERR_PLAN_EVIDENCE_MISSING", "Authorized source location changed."
                )
            origins[identifier] = read_verified(store, evidence).decode("utf-8")
        start, quote = row["evidence_start"], row["evidence_text"]
        if (
            not quote
            or start is None
            or start < 0
            or origins[identifier][start : start + len(quote)] != quote
        ):
            raise blocked(
                "ERR_PLAN_EVIDENCE_MISSING",
                "Authorized source span failed verification.",
            )
    return {
        key: {
            "attribute": row["numeric_payload"].get("attribute"),
            "source_tier": row["source_tier"],
            "entity_key": row["entity_key"],
            "source_material_id": str(row["source_material_id"]),
            "source_article_version_id": str(row["article_version_id"]),
            "evidence_start": row["evidence_start"],
            "evidence_sha256": sha256(
                (row["evidence_text"] or "").encode()
            ).hexdigest(),
            "valid_from": row["valid_from"].isoformat() if row["valid_from"] else None,
            "valid_to": row["valid_to"].isoformat() if row["valid_to"] else None,
            **(
                {
                    "value": row["numeric_payload"].get("value"),
                    "unit": row["numeric_payload"].get("unit"),
                    "system_from": row["system_from"].isoformat()
                    if row.get("system_from")
                    else None,
                }
                if report.get("operation_profile") == exec001_source.PROFILE
                else {}
            ),
        }
        for key, row in current.items()
        if row["evidence_text"] and row["origin_ref"] and row["confirmed_by"]
    }


def _strategy_inputs(
    db: Connection, tenant: UUID, report: dict, at: datetime
) -> tuple[dict[str, dict], dict[str, dict]]:
    selected = set(report["selected_strategies"])
    if report["special_action_strategy"]:
        selected.add(report["special_action_strategy"])
    candidates = {c["strategy_id"]: c for c in report["candidate_strategy_pool"]}
    definitions, operations = {}, {}
    for strategy in sorted(selected):
        version = report["strategy_version"].get(strategy)
        row = next(
            (r for r in catalog(db, strategy) if r["strategy_version"] == version), None
        )
        policy = read_policy(db, tenant, strategy, version, report["platform_id"], at)
        if (
            not row
            or row["lifecycle_status"] != candidates[strategy]["lifecycle"]
            or row["lifecycle_status"].startswith(("S10_", "S11_", "S12_", "S13_"))
            or (policy is not None and freshness(policy, at, None))
        ):
            raise blocked("ERR_PLAN_STRATEGY_STALE", "Strategy eligibility changed.")
        definitions[strategy] = row["definition"]
        current = operations_for(db, strategy, version)
        recorded = {
            (op["operation_id"], op["version"], op["status"])
            for op in candidates[strategy]["operations"]
        }
        if recorded != {
            (op["operation_id"], op["operation_version"], op["implementation_status"])
            for op in current
        }:
            raise blocked("ERR_PLAN_OPERATION_STALE", "Operation registry changed.")
        operations.update({op["operation_id"]: op for op in current})
    return definitions, operations


def bind_source(
    db: Connection,
    store: ObjectStore,
    tenant: UUID,
    report: dict,
    at: datetime,
    *,
    for_review: bool = False,
) -> PlanSource:
    authorize_replay(db, tenant, report)
    if report["mode"] == "CONTROLLED_EXPERIMENT" and report["experiment_approval"]:
        request = DecisionRequest.model_validate(
            {
                k: report[k]
                for k in (
                    "project_id",
                    "article_version_id",
                    "feature_snapshot_id",
                    "platform_id",
                    "surface_type",
                    "mode",
                    "experiment_id",
                    "experiment_version",
                )
            }
        )
        grant = experiment_grant(db, tenant, request, at)
        if (
            grant is None
            or grant["arm"] != report["experiment_arm"]
            or grant["preregistration_hash"]
            != report["experiment_approval"]["preregistration_hash"]
            or not set(report["selected_strategies"])
            <= set(grant["allowed_strategies"])
        ):
            raise blocked("ERR_PLAN_EXPERIMENT_STALE", "Experiment approval changed.")
    version, project = UUID(report["article_version_id"]), UUID(report["project_id"])
    article = workflow_version(db, version)
    continuation_original = workflow_root(db, version)
    latest = get_article(db, article.source_article_id)
    if latest.version_id != (continuation_original or version) or (
        article.tenant_id,
        article.project_id,
        str(article.root_family_id),
    ) != (tenant, project, report["root_family_id"]):
        raise blocked("ERR_PLAN_VERSION_STALE", "Article version binding is stale.")
    decision_at = datetime.fromisoformat(report["decision_timestamp"])
    diagnosis, _ = load_snapshot(
        db,
        tenant,
        UUID(report["feature_snapshot_id"]),
        version,
        decision_at,
        research=report["mode"] == "OFFLINE_SIMULATION",
    )
    original, refs, _ = _verified_document(db, store, article, diagnosis, decision_at)
    if refs != report["document_blocks"]:
        raise blocked(
            "ERR_PLAN_SNAPSHOT_CHANGED", "Decision block inventory has changed."
        )
    raw = original.encode("utf-8")
    record = raw_record(db, version)
    if record is None:
        raise StorageError("Original unavailable.")
    ir = parse_document(
        raw,
        record.input_format,
        version_id=version,
        tenant_id=tenant,
        source_uri=record.raw_object_uri,
        parser_version=diagnosis["document_structure"]["parser_version"],
    )
    facts = _fact_refs(db, store, report, original, at, for_review=for_review)
    if facts.keys() != set(report["authorized_fact_ids"]):
        raise blocked("ERR_PLAN_EVIDENCE_MISSING", "Evidence provenance is incomplete.")
    definitions, operations = _strategy_inputs(db, tenant, report, at)
    # Bind facts to the source block containing the approved entity, with no
    # ambiguous match across repeated paragraphs.
    for fact in facts.values():
        fact["bound_block_ids"] = [
            str(block.block_id)
            for block in ir.blocks
            if block.block_type == "PARAGRAPH"
            and fact["entity_key"]
            and fact["entity_key"] in (block.original_text or "")
        ]
    tokens = {
        str(block.block_id): list(
            dict.fromkeys(PRESERVE_TOKENS.findall(block.original_text or ""))
        )
        for block in ir.blocks
    }
    mapped = block_map(ir, refs)
    if report.get("operation_profile") == open_slots.PROFILE:
        if (
            not isolated_open(db, project)
            or report["mode"] != "OFFLINE_SIMULATION"
            or ir.input_format != "markdown"
            or ir.parser_version != "wp08-ir-3"
        ):
            raise blocked(
                "ERR_PLAN_SLOT_FORBIDDEN",
                "R1 requires current isolated Markdown scope.",
            )
        by_id = {row["block_id"]: row for row in mapped}
        protected_parents = set()
        for item in mapped:
            if item["access"] != "FROZEN":
                continue
            parent = item["parent_block_id"]
            while parent:
                protected_parents.add(parent)
                parent = by_id[parent]["parent_block_id"]
        for item in report["candidate_strategy_pool"]:
            if item["strategy_id"] not in report["selected_strategies"]:
                continue
            recipe = open_slots.RECIPES[item["strategy_id"]]
            targets = item["target_block_ids"]
            row = by_id.get(targets[0]) if len(targets) == 1 else None
            if (
                row is None
                or row["access"] == "FROZEN"
                or row["byte_end"] is None
                or row["block_type"] not in recipe.types
                or row["byte_start"] is None
                or recipe.action == "replace"
                and row["block_id"] in protected_parents
            ):
                raise blocked(
                    "ERR_PLAN_SLOT_FORBIDDEN", "R1 target crosses a protected range."
                )
            row["access"] = "EDITABLE"
            row["read_only_context"] = False
            if recipe.action == "insert_after":
                edge = row["byte_end"]
                row["insertion_after"] = not any(
                    item["access"] == "FROZEN"
                    and item["byte_start"] is not None
                    and item["byte_start"] <= edge <= item["byte_end"]
                    for item in mapped
                )
                if not row["insertion_after"]:
                    raise blocked(
                        "ERR_PLAN_SLOT_FORBIDDEN", "R1 insertion boundary is frozen."
                    )
    exec_proofs = {}
    if (
        report.get("operation_profile") == exec001_source.PROFILE
        and report["selected_strategies"]
    ):
        if report["mode"] != "OFFLINE_SIMULATION" or ir.input_format != "markdown":
            raise blocked(
                "ERR_PLAN_SLOT_FORBIDDEN", "Expected a local Markdown source."
            )
        if (
            exec001_source.SUMMARY in report["selected_strategies"]
            and db.scalar(
                text(
                    "SELECT project_config->'isolated_unpublished' = 'true'::jsonb FROM geo_core.content_portfolios WHERE portfolio_id=:project"
                ),
                {"project": project},
            )
            is not True
        ):
            raise blocked(
                "ERR_PLAN_SLOT_FORBIDDEN",
                "Unpublished-project attestation is no longer current.",
            )
        original_by_id = {b["block_id"]: b for b in mapped}
        proof_blocks = [
            b | {"frozen": original_by_id[b["block_id"]]["access"] == "FROZEN"}
            for b in refs
        ]
        for strategy in report["selected_strategies"]:
            candidate = next(
                c
                for c in report["candidate_strategy_pool"]
                if c["strategy_id"] == strategy
            )
            allowed = candidate["authorized_fact_ids"]
            if strategy == exec001_source.SUMMARY:
                edit = exec001_source.summary(raw, ir, proof_blocks)
            elif strategy == exec001_source.NUMERIC and len(allowed) == 1:
                ident = allowed[0]
                ref = facts[ident]
                quote = next(
                    (
                        row["evidence_text"]
                        for row in facts_at(db, project, at)
                        if str(row["claim_id"]) == ident
                    ),
                    "",
                )
                edit = exec001_source.numeric(
                    raw,
                    ir,
                    proof_blocks,
                    ref | {"claim_id": ident},
                    quote,
                    retained_origin=str(continuation_original)
                    if continuation_original
                    else None,
                )
            else:
                edit = None
            if edit is None or [edit.key] != candidate["target_block_ids"]:
                raise blocked(
                    "ERR_PLAN_SLOT_FORBIDDEN", "Versioned source binding changed."
                )
            row = original_by_id[edit.key]
            row["access"] = "EDITABLE"
            row["read_only_context"] = False
            exec_proofs[strategy] = edit
    if (
        report.get("operation_profile") == AUDIENCE_POLICY
        and AUDIENCE_STRATEGY in report["selected_strategies"]
    ):
        _, disputed, expired = _fact_context(db, project, at, original)
        if disputed or expired:
            raise blocked("ERR_PLAN_FACT_UNAVAILABLE", "Current source facts are held.")
        if ir.input_format != "markdown" or ir.parser_version != "wp08-ir-3":
            raise blocked(
                "ERR_PLAN_SNAPSHOT_CHANGED",
                "The isolated layout requires paste Markdown.",
            )
        eligible = [
            row
            for row in mapped
            if row["block_type"] == "PARAGRAPH"
            and row["access"] != "FROZEN"
            and row["byte_start"] is not None
            and structure_audience(raw[row["byte_start"] : row["byte_end"]].decode())
        ]
        if len(eligible) != 1:
            raise blocked(
                "ERR_PLAN_SLOT_FORBIDDEN",
                "A unique, approved audience span is required.",
            )
        eligible[0]["access"] = "EDITABLE"
    if (
        report.get("operation_profile") in SEMANTIC_PROFILES
        and report["selected_strategies"]
    ):
        _, disputed, expired = _fact_context(db, project, at, original)
        if disputed or expired:
            raise blocked("ERR_PLAN_FACT_UNAVAILABLE", "Current source facts are held.")
        if ir.input_format != "markdown" or ir.parser_version != "wp08-ir-3":
            raise blocked("ERR_PLAN_SNAPSHOT_CHANGED", "The source parser changed.")
        by_id = {row["block_id"]: row for row in mapped}
        for item in report["candidate_strategy_pool"]:
            strategy = item["strategy_id"]
            if strategy not in report["selected_strategies"]:
                continue
            targets = item["target_block_ids"]
            row = by_id.get(targets[0]) if len(targets) == 1 else None
            if (
                row is None
                or row["access"] == "FROZEN"
                or row["block_type"] != "PARAGRAPH"
                or row["byte_start"] is None
                or not variants(
                    strategy,
                    raw[row["byte_start"] : row["byte_end"]].decode(),
                    report["operation_profile"],
                )
            ):
                raise blocked(
                    "ERR_PLAN_SLOT_FORBIDDEN", "The semantic evidence span changed."
                )
            row["access"] = "EDITABLE"
    return PlanSource(
        report,
        mapped,
        facts,
        definitions,
        operations,
        len(original),
        len(raw),
        ir.content_sha256,
        tokens,
        exec_proofs,
        continuation_original,
    )


def validate_selection(report: dict) -> None:
    selected = report["selected_strategies"]
    options = {item["strategy_id"]: item for item in report["solver_inputs"]}
    picked = set(selected)
    constraints = report["constraint_snapshot"]
    requires = tuple(tuple(e) for e in constraints["requires"])
    precedes = tuple(tuple(e) for e in constraints["precedes"])
    if (
        len(picked) != len(selected)
        or not all(key in options and options[key]["eligible"] for key in picked)
        or any(b in picked and a not in picked for a, b in requires)
        or any(a in picked and b in picked for a, b in constraints["excludes"])
        or (picked and not set(constraints["required"]) <= picked)
        or selected
        != stable_order(
            picked, {key: options[key]["rank"] for key in picked}, requires + precedes
        )
    ):
        raise blocked(
            "ERR_PLAN_ORDER_INVALID", "Decision selection or order is invalid."
        )
    budget = report["budget_snapshot"]
    if len(selected) > budget["steps"] or any(
        sum(options[key][name] for key in picked) > budget[name]
        for name in ("edit", "added", "cost")
    ):
        raise blocked(
            "ERR_PLAN_BUDGET_EXCEEDED", "Decision exceeds its recorded budget."
        )
    if picked and report["solver_status"] not in {"FEASIBLE", "OPTIMAL"}:
        raise blocked("ERR_PLAN_ORDER_INVALID", "Selection has no successful solve.")


def _slot(
    source: PlanSource, strategy: str, candidate: dict, option: dict, order: int
) -> dict:
    if source.report.get("operation_profile") == exec001_source.PROFILE:
        proof = (source.exec001_proofs or {})[strategy]
        operation_id = proof.operation_id
        operation = source.operations[operation_id]
        amount = measure(proof.before, proof.after)
        return {
            "step_order": order,
            "strategy_id": strategy,
            "strategy_version": candidate["strategy_version"],
            "operation_id": operation_id,
            "operation_version": operation["operation_version"],
            "operation_state": operation["implementation_status"],
            "kind": "replace",
            "target_block_ids": [proof.key],
            "allowed_fact_ids": candidate["authorized_fact_ids"],
            "protected_entities": source.protected_tokens[proof.key],
            "forbidden_changes": [
                "FROZEN_BYTES",
                "OUTSIDE_TARGET",
                "UNSUPPORTED_FACTS",
            ],
            "parameter_values": {
                "profile": exec001_source.PROFILE,
                "evidence_digest": digest({"bindings": proof.ledger()}),
                **(
                    {"continuation_original_version": str(source.continuation_original)}
                    if source.continuation_original
                    and operation_id in exec001_source.NUMERIC_OPERATIONS
                    else {}
                ),
            },
            "preconditions": operation["preconditions"],
            "verification_requirements": [
                "EXACT_SOURCE_BOUND_EDIT",
                "INDEPENDENT_WP13_REPLAY",
            ],
            "expected_output_type": "BLOCK_PATCH_PROPOSAL",
            "blocked_reasons": [],
            "budget": {
                "edit_basis_points": option["edit"],
                "max_changed_chars": amount.changed,
                "max_added_chars": amount.added,
                "cost_cny_1e4": option["cost"],
            },
        }
    if source.report.get("operation_profile") == AUDIENCE_POLICY:
        if strategy != AUDIENCE_STRATEGY:
            raise blocked(
                "ERR_PLAN_SLOT_FORBIDDEN", "Operation not covered by this profile."
            )
        targets = [
            b["block_id"]
            for b in source.blocks
            if b["access"] == "EDITABLE"
            and b["block_id"] in candidate["target_block_ids"]
        ]
        if len(targets) != 1 or option["added"] <= 0:
            raise blocked(
                "ERR_PLAN_SLOT_FORBIDDEN", "Audience slot is no longer bound."
            )
        return {
            "step_order": order,
            "strategy_id": strategy,
            "strategy_version": candidate["strategy_version"],
            "operation_id": AUDIENCE_OPERATION,
            "operation_version": AUDIENCE_OPERATION_VERSION,
            "operation_state": "DEFINITION_ONLY",
            "kind": "replace",
            "target_block_ids": targets,
            "allowed_fact_ids": [],
            "protected_entities": [],
            "forbidden_changes": [
                "NON_WHITESPACE_CHANGES",
                "FROZEN_BYTES",
                "OUTSIDE_TARGET",
            ],
            "parameter_values": {"profile": AUDIENCE_POLICY},
            "preconditions": [
                "tenant_and_version_bound",
                "unique_original_audience_block",
            ],
            "verification_requirements": ["EXACT_INSERT_ONLY_AND_REVERSIBLE"],
            "expected_output_type": "BLOCK_PATCH_PROPOSAL",
            "blocked_reasons": [],
            "budget": {
                "edit_basis_points": option["edit"],
                "max_changed_chars": option["added"],
                "max_added_chars": option["added"],
                "cost_cny_1e4": option["cost"],
            },
        }
    if source.report.get("operation_profile") in SEMANTIC_PROFILES:
        template = SEMANTIC_TEMPLATES[strategy]
        targets = [
            b["block_id"]
            for b in source.blocks
            if b["access"] == "EDITABLE"
            and b["block_id"] in candidate["target_block_ids"]
        ]
        if len(targets) != 1 or candidate["semantic_changed_cap"] <= 0:
            raise blocked(
                "ERR_PLAN_SLOT_FORBIDDEN", "Semantic evidence is unavailable."
            )
        return {
            "step_order": order,
            "strategy_id": strategy,
            "strategy_version": candidate["strategy_version"],
            "operation_id": template.operation_id,
            "operation_version": SEMANTIC_PROFILES[source.report["operation_profile"]],
            "operation_state": "DEFINITION_ONLY",
            "kind": "replace",
            "target_block_ids": targets,
            "allowed_fact_ids": [],
            "protected_entities": [],
            "forbidden_changes": [
                "FROZEN_BYTES",
                "OUTSIDE_TARGET",
                "UNSUPPORTED_SEMANTICS",
            ],
            "parameter_values": {"profile": source.report["operation_profile"]},
            "preconditions": ["versioned_source_span", "isolation_mock_approval"],
            "verification_requirements": ["CLOSED_SOURCE_VARIANT", "SOURCE_SPAN_MAP"],
            "expected_output_type": "BLOCK_PATCH_PROPOSAL",
            "blocked_reasons": [],
            "budget": {
                "edit_basis_points": option["edit"],
                "max_changed_chars": candidate["semantic_changed_cap"],
                "max_added_chars": option["added"],
                "cost_cny_1e4": option["cost"],
            },
        }
    if source.report.get("operation_profile") == open_slots.PROFILE:
        recipe = open_slots.RECIPES[strategy]
        return {
            "step_order": order,
            "strategy_id": strategy,
            "strategy_version": candidate["strategy_version"],
            "operation_id": recipe.operation,
            "operation_version": open_slots.VERSION,
            "operation_state": "DEFINITION_ONLY",
            "kind": recipe.kind,
            "target_block_ids": candidate["target_block_ids"],
            "allowed_fact_ids": candidate["authorized_fact_ids"],
            "protected_entities": [
                token
                for key in candidate["target_block_ids"]
                for token in source.protected_tokens[key]
            ],
            "forbidden_changes": [
                "FROZEN_BYTES",
                "OUTSIDE_TARGET",
                "UNAUTHORIZED_FACTS",
                "CHANGED_QUALIFIERS",
            ],
            "parameter_values": {"profile": open_slots.PROFILE},
            "preconditions": [
                "isolated_project",
                "current_review",
                "exact_source_version",
            ],
            "verification_requirements": [
                "WP13_INDEPENDENT_SOURCE_AND_EVIDENCE",
                "CHECK_FROZEN_BYTES",
            ],
            "expected_output_type": "BLOCK_PATCH_PROPOSAL",
            "blocked_reasons": [],
            "budget": {
                "edit_basis_points": option["edit"],
                "max_changed_chars": candidate["r1_changed_cap"],
                "max_added_chars": option["added"],
                "cost_cny_1e4": option["cost"],
            },
        }
    operation_id, kind, _ = RECIPES[strategy]
    operation = source.operations[operation_id]
    acceptable = {"TITLE", "HEADING"} if kind == "heading_replace" else {"PARAGRAPH"}
    targets = [
        block
        for block in source.blocks
        if block["block_id"] in candidate["target_block_ids"]
        and block["access"] == "EDITABLE"
        and block["block_type"] in acceptable
        and (kind != "insert_after" or block["insertion_after"])
    ]
    # No fuzzy fallback for fact edits. Require a uniquely grounded target.
    required = set(operation["required_inputs"]) - {"versioned_document"}
    required |= set(
        source.strategy_definitions[strategy]["fact_requirements"][
            "required_fact_types"
        ]
    )
    candidates = defaultdict(list)
    for fact_id in sorted(candidate["authorized_fact_ids"]):
        fact = source.fact_refs[fact_id]
        candidates[fact["attribute"]].append(fact_id)
    facts = [candidates[k][0] for k in sorted(required) if len(candidates[k]) == 1]
    if facts:
        targets = [
            block
            for block in targets
            if all(
                source.fact_refs[key]["bound_block_ids"] == [block["block_id"]]
                for key in facts
            )
        ]
    binding_complete = len(facts) == len(required) and (
        not required or len(targets) == 1
    )
    if not binding_complete:
        facts, targets = [], []
    first = targets[:1]
    changed = source.original_chars * option["edit"] // 10000
    reserved = min(
        changed, sum(b["codepoint_end"] - b["codepoint_start"] for b in first)
    )
    errors = []
    if not binding_complete:
        errors.append("FACT_SLOT_BINDING_REQUIRED")
    if not first:
        errors.append("NO_SAFE_TARGET")
    if not reserved:
        errors.append("NO_EDIT_BUDGET")
    if operation["implementation_status"] != "BYTE_IDENTITY":
        errors.append("EXECUTOR_UNAVAILABLE")
    cap = changed if kind == "insert_after" and first else reserved
    return {
        "step_order": order,
        "strategy_id": strategy,
        "strategy_version": candidate["strategy_version"],
        "operation_id": operation_id,
        "operation_version": operation["operation_version"],
        "operation_state": operation["implementation_status"],
        "kind": kind,
        "target_block_ids": [b["block_id"] for b in first],
        "allowed_fact_ids": sorted(facts) if first else [],
        "protected_entities": [
            token
            for block in first
            for token in source.protected_tokens[block["block_id"]]
        ],
        "forbidden_changes": [
            "FROZEN_BYTES",
            "UNAUTHORIZED_FACTS",
            "UNVERIFIED_NUMBERS_OR_ENTITIES",
            "PARENT_REGION_EDIT",
            "OUTSIDE_TARGET",
            "CHANGE_DISCLAIMER_OR_REFERENCE",
        ],
        "parameter_values": {},
        "preconditions": operation["preconditions"],
        "verification_requirements": operation["validation_rules"],
        "expected_output_type": "BLOCK_PATCH_PROPOSAL",
        "blocked_reasons": errors,
        "budget": {
            "edit_basis_points": option["edit"],
            "max_changed_chars": cap,
            "max_added_chars": min(option["added"], cap),
            "cost_cny_1e4": option["cost"],
        },
    }


def build(source: PlanSource, plan_id: UUID, at: datetime) -> dict:
    report = source.report
    validate_selection(report)
    action = ActionType(report["action"])
    route = ROUTES[action]
    if action == ActionType.HOLD_PUBLISH and report["reason"].startswith("SOLVER_"):
        route = "SOLVER_FAILURE"
    picked = report["selected_strategies"]
    candidate = {
        item["strategy_id"]: item for item in report["candidate_strategy_pool"]
    }
    options = {item["strategy_id"]: item for item in report["solver_inputs"]}
    slots, unbound = [], []
    if route == "BOUNDED_SLOTS":
        for strategy in picked:
            if strategy not in RECIPES and not (
                strategy in exec001_source.OPS
                and report.get("operation_profile") == exec001_source.PROFILE
                or strategy == AUDIENCE_STRATEGY
                and report.get("operation_profile") == AUDIENCE_POLICY
                or strategy in SEMANTIC_TEMPLATES
                and report.get("operation_profile") in SEMANTIC_PROFILES
                or strategy in open_slots.RECIPES
                and report.get("operation_profile") == open_slots.PROFILE
            ):
                unbound.append(
                    {"strategy_id": strategy, "reason": "NO_APPROVED_SELECTION_RULE"}
                )
                continue
            slot = _slot(
                source, strategy, candidate[strategy], options[strategy], len(slots) + 1
            )
            if slot["target_block_ids"] and slot["budget"]["max_changed_chars"] > 0:
                slots.append(slot)
            else:
                unbound.append(
                    {"strategy_id": strategy, "reason": slot["blocked_reasons"][0]}
                )
    budget = report["budget_snapshot"].copy()
    if action == ActionType.MICRO_EDIT:
        budget["edit"] = min(1500, budget["edit"])
    if route != "BOUNDED_SLOTS":
        budget = dict.fromkeys(budget, 0)
    identity = source.operations.get("OP_18A") if action == ActionType.NO_OP else None
    archive = {
        "metadata_version": RULESET,
        **(
            {
                "operation_profile": report["operation_profile"],
                "parser_version": report.get("exec001_parser_version", "wp08-ir-3"),
            }
            if report.get("operation_profile")
            in {
                AUDIENCE_POLICY,
                exec001_source.PROFILE,
                open_slots.PROFILE,
                *SEMANTIC_PROFILES,
            }
            else {}
        ),
        "plan": {
            "schema_version": "1.0",
            "plan_id": str(plan_id),
            "trace_id": report["trace_id"],
            "snapshot_id": report["feature_snapshot_id"],
            "action_mode": action.value,
            "max_edit_ratio": budget["edit"] / 10000,
            "immutable_block_ids": [
                b["block_id"] for b in source.blocks if b["access"] == "FROZEN"
            ],
            "authorized_fact_ids": [],
            "ordered_steps": [],
        },
        "decision_id": report["decision_id"],
        **(
            {"source_article_id": report["source_article_id"]}
            if report.get("operation_profile") == exec001_source.PROFILE
            else {}
        ),
        "article_version_id": report["article_version_id"],
        "root_family_id": report["root_family_id"],
        "feature_snapshot_id": report["feature_snapshot_id"],
        "feature_version": report["feature_version"],
        "source_content_sha256": source.content_sha256,
        "source_codepoints": source.original_chars,
        "source_bytes": source.original_bytes,
        "scope": {
            k: report[k]
            for k in ("tenant_id", "project_id", "platform_id", "surface_type", "mode")
        },
        "original_decision": {
            k: report[k]
            for k in (
                "decision_mechanism",
                "exploration_prob",
                "experiment_id",
                "experiment_version",
                "experiment_arm",
                "decision_timestamp",
                "as_of_ts",
                "solver_status",
                "reason",
            )
        },
        "selected_strategy_ids": picked,
        "strategy_versions": {
            s: report["strategy_version"][s]
            for s in picked
            + (
                [report["special_action_strategy"]]
                if report["special_action_strategy"]
                else []
            )
        },
        "disposition": route,
        "missing_fact_requests": report["missing_fact_requests"],
        "content_disposition": "PRESERVE_ORIGINAL_UNTIL_EXECUTION",
        "publication_gate": "HOLD_PUBLISH",
        "no_op_semantics": {
            "preserve_original_bytes": True,
            "experiment_control": report["experiment_arm"] == "G00",
            "solver_optimal_no_op": action == ActionType.NO_OP
            and report["reason"] == "NO_OP_NON_POSITIVE"
            and report["solver_status"] == "OPTIMAL",
            "abnormal_fallback": route == "SOLVER_FAILURE"
            or (action == ActionType.NO_OP and report["reason"] == "NO_OP_EMPTY"),
            "publication_allowed": False,
            "publication_held": True,
            "request_missing_facts": action == ActionType.REQUEST_MISSING_FACTS,
            "human_review_required": report["manual_review_required"],
        },
        "manual_review_required": report["manual_review_required"],
        "byte_identity_operation": (
            {
                "operation_id": "OP_18A",
                "operation_version": identity["operation_version"],
            }
            if identity
            else None
        ),
        "technical_operations": sorted(
            op["operation_id"]
            for op in source.operations.values()
            if op["parent_strategy_id"] == TECHNICAL and route == "TECHNICAL_TICKET"
        ),
        "unbound": unbound,
        "budget": budget,
        "slots": slots,
        "blocks": source.blocks,
        "fact_refs": {},
        "plan_revision": 1,
        "parent_plan_id": None,
        "created_at": at.isoformat(),
    }
    return finish_archive(archive, source)


def _instruction(strategy: str, archive: dict) -> str:
    if archive.get("operation_profile") == exec001_source.PROFILE:
        return (
            "以版本化原文句子建立结构化摘要，保留每条限定。"
            if strategy == exec001_source.SUMMARY
            else "仅使用当前授权的同主体原文工况绑定同一数值句。"
        )
    if (
        archive.get("operation_profile") == AUDIENCE_POLICY
        and strategy == AUDIENCE_STRATEGY
    ):
        return AUDIENCE_INSTRUCTION
    if archive.get("operation_profile") in SEMANTIC_PROFILES:
        from geo.generation.semantic_templates import instruction

        return instruction(strategy, archive["operation_profile"])
    if archive.get("operation_profile") == open_slots.PROFILE:
        return open_slots.RECIPES[strategy].instruction
    return RECIPES[strategy][2]


def finish_archive(archive: dict, source: PlanSource) -> dict:
    plan, slots = archive["plan"], archive["slots"]
    plan["max_edit_ratio"] = archive["budget"]["edit"] / 10000
    plan["ordered_steps"] = [
        {
            "step_order": s["step_order"],
            "strategy_id": s["strategy_id"],
            "target_block_ids": s["target_block_ids"],
            "instruction": _instruction(s["strategy_id"], archive)
            + " 严格使用本步骤的目标、事实白名单与预算。",
        }
        for s in slots
    ]
    facts = sorted({fact for slot in slots for fact in slot["allowed_fact_ids"]})
    plan["authorized_fact_ids"] = facts
    archive["fact_refs"] = {key: source.fact_refs[key] for key in facts}
    archive["parameter_snapshot"] = {
        "ruleset": RULESET,
        "slot_parameters": [
            {"operation_id": s["operation_id"], "values": s["parameter_values"]}
            for s in slots
        ],
    }
    archive["parameter_snapshot_hash"] = digest(archive["parameter_snapshot"])
    archive["estimated_reservations"] = {
        key: sum(s["budget"][key] for s in slots)
        for key in (
            "edit_basis_points",
            "max_changed_chars",
            "max_added_chars",
            "cost_cny_1e4",
        )
    }
    last_target = {}
    for slot in slots:
        targets = slot["target_block_ids"]
        slot["depends_on_steps"] = sorted(
            {last_target[b] for b in targets if b in last_target}
        )
        last_target.update(dict.fromkeys(targets, slot["step_order"]))
    validate_archive(archive, source)
    return archive


def validate_archive(archive: dict, source: PlanSource) -> None:
    """Apply the five plan gates to both new and previously archived material."""
    wire = _validate_schema(archive)
    _validate_references(archive, source, wire)
    _validate_order(archive["slots"], source)
    _validate_authority(archive, source, wire)
    _validate_budget(archive, source, wire)


def _validate_schema(archive: dict) -> WirePlan:
    try:
        wire = validate_wire(archive["plan"])
        for item in archive["slots"]:
            BoundSlot.model_validate(item)
    except (ValidationError, SchemaError):
        raise blocked(
            "ERR_PLAN_SCHEMA_INVALID", "The plan schema rejected the archive."
        ) from None
    return wire


def _validate_references(archive: dict, source: PlanSource, wire: WirePlan) -> None:
    report = source.report
    fields = (
        "decision_id",
        "article_version_id",
        "root_family_id",
        "feature_snapshot_id",
    )
    scope = ("tenant_id", "project_id", "mode", "platform_id", "surface_type")
    if (
        any(archive[k] != report[k] for k in fields)
        or any(archive["scope"][k] != report[k] for k in scope)
        or archive["metadata_version"] != RULESET
        or archive.get("operation_profile") != report.get("operation_profile")
        or (
            archive.get("operation_profile") == exec001_source.PROFILE
            and (
                archive.get("parser_version") != report.get("exec001_parser_version")
                or archive.get("source_article_id") != report.get("source_article_id")
            )
        )
        or (
            archive.get("operation_profile")
            in {AUDIENCE_POLICY, open_slots.PROFILE, *SEMANTIC_PROFILES}
            and archive.get("parser_version") != "wp08-ir-3"
        )
        or archive["blocks"] != source.blocks
        or archive["source_content_sha256"] != source.content_sha256
        or str(wire.snapshot_id) != report["feature_snapshot_id"]
        or str(wire.trace_id) != report["trace_id"]
        or wire.action_mode != report["action"]
        or len(wire.ordered_steps) != len(archive["slots"])
    ):
        raise blocked("ERR_PLAN_SNAPSHOT_CHANGED", "Plan source binding is invalid.")


def _validate_order(slots: list[dict], source: PlanSource) -> None:
    validate_selection(source.report)
    order = source.report["selected_strategies"]
    subsequence = [s["strategy_id"] for s in slots]
    if subsequence != [s for s in order if s in subsequence]:
        raise blocked(
            "ERR_PLAN_ORDER_INVALID", "Plan does not follow the decision order."
        )
    seen = {}
    for slot in slots:
        ids = slot["target_block_ids"]
        if slot["depends_on_steps"] != sorted(
            {seen[key] for key in ids if key in seen}
        ):
            raise blocked("ERR_PLAN_ORDER_INVALID", "Missing same-block dependency.")
        seen.update(dict.fromkeys(ids, slot["step_order"]))


def _validate_authority(archive: dict, source: PlanSource, wire: WirePlan) -> None:
    blocks = {b["block_id"]: b for b in source.blocks}
    slots = archive["slots"]
    allowed = {f for s in slots for f in s["allowed_fact_ids"]}
    if (
        {str(f) for f in wire.authorized_fact_ids} != allowed
        or not allowed <= source.fact_refs.keys()
        or archive["fact_refs"] != {key: source.fact_refs[key] for key in allowed}
    ):
        raise blocked(
            "ERR_PLAN_FACT_UNAVAILABLE", "Whitelist does not match the slot scope."
        )
    if set(wire.immutable_block_ids) != {
        k for k, b in blocks.items() if b["access"] == "FROZEN"
    }:
        raise blocked("ERR_PLAN_SLOT_FORBIDDEN", "The freeze mask changed.")
    candidates = {c["strategy_id"]: c for c in source.report["candidate_strategy_pool"]}
    options = {row["strategy_id"]: row for row in source.report["solver_inputs"]}
    claimed = {}
    for step, slot in zip(wire.ordered_steps, slots, strict=True):
        strategy = slot["strategy_id"]
        recipe = RECIPES.get(strategy)
        if recipe is None and not (
            strategy in exec001_source.OPS
            and archive.get("operation_profile") == exec001_source.PROFILE
            or strategy == AUDIENCE_STRATEGY
            and archive.get("operation_profile") == AUDIENCE_POLICY
            or strategy in SEMANTIC_TEMPLATES
            and archive.get("operation_profile") in SEMANTIC_PROFILES
            or strategy in open_slots.RECIPES
            and archive.get("operation_profile") == open_slots.PROFILE
        ):
            raise blocked(
                "ERR_PLAN_SLOT_FORBIDDEN", "Unknown operation selection rule."
            )
        base = _slot(
            source, strategy, candidates[strategy], options[strategy], step.step_order
        )
        if (
            step.strategy_id != strategy
            or step.target_block_ids != slot["target_block_ids"]
            or not set(slot["target_block_ids"]) <= set(base["target_block_ids"])
            or step.instruction
            != _instruction(strategy, archive)
            + " 严格使用本步骤的目标、事实白名单与预算。"
            or any(
                slot[key] != value
                for key, value in base.items()
                if key not in {"budget", "target_block_ids"}
            )
        ):
            raise blocked(
                "ERR_PLAN_SLOT_FORBIDDEN",
                "Slot exceeds its versioned operation recipe.",
            )
        for key in slot["target_block_ids"]:
            region = blocks[key]
            low, high = region["byte_start"], region["byte_end"]
            if key not in claimed and any(
                left < high and right > low for left, right in claimed.values()
            ):
                raise blocked(
                    "ERR_PLAN_SLOT_FORBIDDEN", "Overlapping distinct target regions."
                )
            claimed[key] = (low, high)


def _validate_budget(archive: dict, source: PlanSource, wire: WirePlan) -> None:
    budget, reported = archive["budget"], archive["estimated_reservations"]
    slots = archive["slots"]
    used = {key: sum(slot["budget"][key] for slot in slots) for key in reported}
    ceiling = source.report["budget_snapshot"]
    options = {row["strategy_id"]: row for row in source.report["solver_inputs"]}
    for slot in slots:
        option = options[slot["strategy_id"]]
        cap = slot["budget"]
        if (
            cap["edit_basis_points"] != option["edit"]
            or cap["cost_cny_1e4"] != option["cost"]
            or not 0
            < cap["max_changed_chars"]
            <= source.original_chars * option["edit"] // 10000
            or cap["max_added_chars"] > min(option["added"], cap["max_changed_chars"])
        ):
            raise blocked(
                "ERR_PLAN_BUDGET_EXCEEDED",
                "Operation budget exceeds the bound reservation.",
            )
    if (
        used != reported
        or any(
            type(v) is not int or not 0 <= v <= ceiling[k] for k, v in budget.items()
        )
        or wire.max_edit_ratio != budget["edit"] / 10000
        or used["edit_basis_points"] > budget["edit"]
        or used["max_changed_chars"] > source.original_chars * budget["edit"] // 10000
        or used["max_added_chars"] > budget["added"]
        or used["cost_cny_1e4"] > budget["cost"]
        or len(slots) > budget["steps"]
        or archive["publication_gate"] != "HOLD_PUBLISH"
    ):
        raise blocked(
            "ERR_PLAN_BUDGET_EXCEEDED",
            "Cumulative plan budget or delivery gate exceeded.",
        )
