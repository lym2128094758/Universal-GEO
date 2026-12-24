"""Scheme Zero orchestration following 9B-3 §5.1."""

import json
import re
from collections import defaultdict
from dataclasses import asdict
from datetime import datetime
from decimal import Decimal
from hashlib import sha256
from itertools import combinations
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.engine import Connection

from geo.application.article_diagnosis import decision_now, facts_at
from geo.application.content_errors import ContentError, forbidden
from geo.decision import open_research
from geo.decision.context_supply import conservative_soft_gate, observe, overlap_signal
from geo.decision.gating import Disposition, finish, preflight
from geo.decision.models import DecisionRequest
from geo.decision.ranker_port import (
    ColdStartRanker,
    RankerPort,
    ScoreInputs,
    policy_config,
    severity,
)
from geo.decision.semantic_diagnostics import inspect_targets
from geo.decision.solver_cpsat import (
    Budget,
    Constraints,
    Option,
    omission_reasons,
    optimize,
)
from geo.document_processing.audience_layout import POLICY as AUDIENCE_POLICY
from geo.document_processing.audience_layout import STRATEGY as AUDIENCE_STRATEGY
from geo.document_processing.audience_layout import structure_audience
from geo.document_processing.ir import parse_document
from geo.features.manifest import manifest
from geo.generation import exec001_source, open_slots
from geo.generation.patch_engine import measure
from geo.generation.semantic_templates import (
    LEGACY_POLICY,
    TEMPLATES,
)
from geo.generation.semantic_templates import POLICY as SEMANTIC_POLICY
from geo.infrastructure.db.repos.decision_repo import (
    experiment_grant,
    history_at,
    load_snapshot,
)
from geo.infrastructure.db.repos.retention_repo import (
    ancestry,
    raw_record,
    read_verified,
)
from geo.infrastructure.db.repos.strategy_repo import (
    catalog,
    operations_for,
    read_graph,
    read_policy,
)
from geo.infrastructure.db.repos.workflow_source import workflow_root, workflow_version
from geo.infrastructure.storage.object_store import ObjectStore, StorageError
from geo.shared.contracts.enums import ActionType
from geo.strategies.lifecycle import freshness
from geo.strategies.loader import NO_OP, TECHNICAL
from geo.strategies.predicates import (
    Signal,
    Truth,
    conjunction,
    disjunction,
    evaluate,
    field_registry,
)

PROTECT = re.compile(
    r"合同|保密条款|依法|适用条件|原始证据|不接受转让|认证编号|许可编号|(?:售价|金额|价格).{0,12}\d"
)
PRICE = re.compile(r"(售价|报价|价格|收费).{0,12}\d")
SUMMARY = re.compile(r"^(摘要|要点|内容提要|执行摘要)(?:\s|[:：]|$)")


def _authorized_article(db: Connection, tenant: UUID, project: UUID, version: UUID):
    article = workflow_version(db, version)
    if (article.tenant_id, article.project_id) != (tenant, project):
        raise forbidden()
    return article


def _verified_document(
    db: Connection, store: ObjectStore, article, diagnosis: dict, at: datetime
):
    record = raw_record(db, article.version_id)
    if record is None or record.created_at > at:
        raise StorageError("No PIT original.")
    ancestry(db, article.version_id)
    raw = read_verified(store, record)
    if sha256(raw).hexdigest() != diagnosis["document_structure"]["content_sha256"]:
        raise StorageError("Diagnosis cannot be bound to the original object.")
    ir = parse_document(
        raw,
        record.input_format,
        version_id=article.version_id,
        tenant_id=article.tenant_id,
        source_uri=record.raw_object_uri,
        parser_version=diagnosis["document_structure"]["parser_version"],
    )
    blocks = {str(block.block_id): block for block in ir.blocks}
    if ir.parser_version != diagnosis["document_structure"]["parser_version"]:
        raise StorageError("The recorded parser version cannot be reproduced.")
    protected = set()
    for item in diagnosis["frozen_blocks"]:
        block = blocks.get(item["block_id"])
        if (
            block is None
            or item["article_version_id"] != str(article.version_id)
            or (block.source_byte_start, block.source_byte_end, block.content_sha256)
            != (item["byte_start"], item["byte_end"], item["original_sha256"])
        ):
            raise StorageError("Freeze hash or original offset differs.")
        protected.add(item["block_id"])
    protected.update(
        key for key, block in blocks.items() if PROTECT.search(block.normalized_text)
    )
    covered = sorted(
        (block.source_byte_start, block.source_byte_end)
        for key, block in blocks.items()
        if key in protected and block.position_status == "EXACT"
    )
    end = length = 0
    for left, right in covered:
        length += max(0, right - max(left, end))
        end = max(end, right)
    block_refs = [
        {
            "block_id": key,
            "type": block.block_type,
            "byte_start": block.source_byte_start,
            "byte_end": block.source_byte_end,
            "sha256": block.content_sha256,
            "frozen": key in protected or block.position_status != "EXACT",
        }
        for key, block in blocks.items()
    ]
    return raw.decode(), block_refs, length / max(1, len(raw))


def _scope_matches(scope: dict, request: DecisionRequest) -> bool:
    return (
        scope.get("project_id") == str(request.project_id)
        and (
            scope.get("query_id") is None or scope["query_id"] == str(request.query_id)
        )
        and (
            scope.get("platform_id") is None
            or scope["platform_id"] == request.platform_id
        )
        and (
            scope.get("surface_type") is None
            or scope["surface_type"] == request.surface_type
        )
    )


def _extract_signals(
    rows: dict, request: DecisionRequest, authorized_claims: set[str]
) -> tuple[dict, dict]:
    features, history = {}, {}
    for spec in manifest()["features"]:
        key = spec["feature_id"]
        matches = [
            row
            for row in rows.get(key, [])
            if _scope_matches(row["scope"] or {}, request)
        ]
        if key == "F_EV_DIR":
            for row in matches:
                scope = row["scope"]
                value = row["value_jsonb"].get("value")
                if (
                    scope.get("strategy_id")
                    and isinstance(value, dict)
                    and row["availability"] == "AVAILABLE"
                ):
                    pair = (scope["strategy_id"], scope.get("strategy_version"))
                    history.setdefault(pair, []).append(row)
            features[key] = {
                "status": "SCOPED_DYNAMIC_EVIDENCE",
                "value": None,
                "reason": "SELECTED_PER_STRATEGY_SNAPSHOT",
            }
            continue
        if len(matches) != 1:
            features[key] = {
                "status": "MISSING",
                "value": None,
                "reason": "AMBIGUOUS_SCOPE" if matches else "NO_PIT_SCOPED_VALUE",
            }
            continue
        row = matches[0]
        entry = row["value_jsonb"]
        refs = {
            ref["claim_id"]
            for ref in entry.get("references", [])
            if isinstance(ref, dict) and "claim_id" in ref
        }
        visible = refs <= authorized_claims
        features[key] = {
            "status": row["availability"] if visible else "REVOKED",
            "value": entry["value"] if visible else None,
            "reason": entry.get("reason")
            if visible
            else "FACT_REFERENCE_NOT_AUTHORIZED",
            "feature_version": row["feature_version"],
            "scope_key": row["scope_key"],
            "available_at": row["available_at"],
            "computed_at": row["computed_at"],
            "as_of_ts": row["as_of_ts"],
            "computation": row["provenance"],
            "approximate": entry.get("approximate"),
            "fact_ids": sorted(refs) if visible else [],
        }
    return features, {
        key: items[0] for key, items in history.items() if len(items) == 1
    }


def _fact_context(
    db: Connection, project: UUID, at: datetime, original: str
) -> tuple[list[dict], bool, bool]:
    facts = facts_at(db, project, at)
    relevant = [
        row for row in facts if row["entity_key"] and row["entity_key"] in original
    ]
    conflicts = db.execute(
        text("""
        SELECT f.claim_status,f.entity_key,f.numeric_payload,f.scope_conditions,f.valid_period @> CAST(:at AS timestamptz) AS valid
        FROM geo_core.factual_claims f JOIN geo_core.active_materials m
          ON m.material_id=f.source_material_id AND m.tenant_id=f.tenant_id
        JOIN geo_core.fact_candidates c ON c.candidate_id=f.candidate_id
        WHERE f.project_id=:project AND m.corpus_zone='fact' AND f.source_tier IN ('A','B')
          AND f.sys_period @> CAST(:at AS timestamptz) AND m.approved_at<=:at AND m.created_at<=:at
          AND c.confirmed_at<=:at AND f.claim_status IN ('ACTIVE','DISPUTED')
          AND NOT EXISTS (SELECT 1 FROM geo_core.restricted_material_versions rv WHERE rv.version_id=m.article_version_id)
    """),
        {"project": project, "at": at},
    ).mappings()
    observed = defaultdict(set)
    disputed = False
    any_known_relevant = False
    for row in conflicts:
        if not row["entity_key"] or row["entity_key"] not in original:
            continue
        any_known_relevant = True
        if not row["valid"]:
            continue
        disputed |= row["claim_status"] == "DISPUTED"
        payload = row["numeric_payload"]
        if "attribute" in payload and "value" in payload:
            identity = json.dumps(
                [
                    row["entity_key"],
                    payload["attribute"],
                    payload.get("unit"),
                    row["scope_conditions"],
                ],
                sort_keys=True,
            )
            observed[identity].add(json.dumps(payload["value"], sort_keys=True))
    return (
        facts,
        disputed or any(len(terms) > 1 for terms in observed.values()),
        any_known_relevant and not relevant,
    )


def _profile(
    request: DecisionRequest, original: str, block_refs: list[dict], disputed: bool
) -> dict:
    user = (
        request.simulation_context.model_dump(exclude_none=True)
        if request.simulation_context is not None
        else {}
    )
    lead = next((b for b in block_refs if b["type"] == "PARAGRAPH"), None)
    # Security-derived flags always take precedence over simulation hints.
    return user | {
        "has_price": bool(PRICE.search(original)) or user.get("has_price") is True,
        "protected_lead": bool(lead and lead["frozen"])
        or user.get("protected_lead") is True,
        "protected_heading": any(
            b["frozen"] for b in block_refs if b["type"] in {"TITLE", "HEADING"}
        )
        or user.get("protected_heading") is True,
        "disputed_facts": disputed,
        "has_structured_summary": user.get(
            "has_structured_summary",
            any(SUMMARY.search(line.strip("# ")) for line in original.splitlines()),
        ),
        "char_count": len(original),
    }


def _targets(strategy: dict, blocks: list[dict]) -> list[str]:
    scope = strategy["execution_program"]["edit_scope"]
    if scope in {"none", "technical_metadata"}:
        return []
    if scope == "lead_paragraph":
        lead = next((b for b in blocks if b["type"] == "PARAGRAPH"), None)
        return [lead["block_id"]] if lead and not lead["frozen"] else []
    if scope in {"headings_only", "metadata_and_headings"}:
        return [
            b["block_id"]
            for b in blocks
            if b["type"] in {"TITLE", "HEADING"} and not b["frozen"]
        ]
    return [
        b["block_id"]
        for b in blocks
        if b["type"] in {"PARAGRAPH", "TABLE_ROW", "LIST_ITEM"} and not b["frozen"]
    ]


def _candidate(
    db,
    record: dict,
    tenant: UUID,
    request: DecisionRequest,
    at: datetime,
    grant: dict | None,
    signals: dict,
    facts: list[dict],
    blocks: list[dict],
    original: str,
    tombstones: list[str],
    cfg: dict,
    dynamic: dict | None,
    ranker: RankerPort,
) -> tuple[dict, Option | None]:
    key, version, definition = (
        record["strategy_id"],
        record["strategy_version"],
        record["definition"],
    )
    state = record["lifecycle_status"]
    fields = field_registry()
    if dynamic:
        payload = dynamic["value_jsonb"]["value"]
        signals = signals | {
            name: Signal(
                payload[spec.component],
                feature_version=dynamic["feature_version"],
                scope_key=dynamic["scope_key"],
            )
            for name, spec in fields.items()
            if spec.component is not None
        }
    else:
        payload = {}
    guards = definition["conditions"]
    applicability = []
    exclusions = []
    required = conjunction(
        [
            evaluate(node, signals, fields, applicability)
            for node in guards["applicable_all"]
        ]
    )
    excluded = disjunction(
        [
            evaluate(node, signals, fields, exclusions)
            for node in guards["exclusion_any"]
        ]
    )
    recalled = required == Truth.TRUE and excluded == Truth.FALSE
    factspec = definition["fact_requirements"]
    tiers = {"A": 0, "B": 1, "C": 2, "D": 3, "NONE": 4}
    required_facts = set(factspec["required_fact_types"])
    bound = defaultdict(set)
    for row in facts:
        attribute = row["numeric_payload"].get("attribute")
        tier = row["source_tier"]
        if (
            attribute in required_facts
            and tier in {"A", "B"}
            and tiers[tier] <= tiers[factspec["min_source_tier"]]
            and row["entity_key"] in original
        ):
            bound[attribute].add(str(row["claim_id"]))
    missing = sorted(required_facts - bound.keys())
    policy = read_policy(db, tenant, key, version, request.platform_id, at)
    policy_reasons = list(freshness(policy, at, None)) if policy is not None else []
    reasons = []
    if not recalled:
        reasons.append(
            "DSL_UNKNOWN"
            if Truth.UNKNOWN in {required, excluded}
            else "DSL_NOT_APPLICABLE"
        )
    if recalled and missing:
        reasons.append("AUTHORIZED_FACTS_MISSING")
    targets = _targets(definition, blocks)
    if key not in {NO_OP, TECHNICAL} and not targets:
        reasons.append("EDIT_TARGET_FROZEN_OR_UNKNOWN")
    if key in tombstones and key != NO_OP:
        reasons.append("NEGATIVE_TOMBSTONE")
    reasons.extend(policy_reasons)
    if key != NO_OP:
        if request.mode == "CONTROLLED_EXPERIMENT" and (
            not grant
            or key not in grant["allowed_strategies"]
            or state != "S6_LIVE_RCT_L3"
        ):
            reasons.append("EXPERIMENT_OR_LIFECYCLE_NOT_AUTHORIZED")
        elif request.mode == "PRODUCTION":
            if state not in {"S7_CONDITIONAL_CANARY", "S8_PRODUCTION"}:
                reasons.append("LIFECYCLE_NOT_PRODUCTION")
            if policy is None:
                reasons.append("NO_PLATFORM_APPROVAL")
            if not cfg["production_weights_approved"]:
                reasons.append("NO_APPROVED_PRODUCTION_RANKER")
        elif state in {"S12_RETIRED_NEGATIVE", "S13_DORMANT_ARCHIVE"}:
            reasons.append("LIFECYCLE_INACTIVE")
    ops = operations_for(db, key, version)
    executable = all(op["implementation_status"] != "DEFINITION_ONLY" for op in ops)
    if request.mode != "OFFLINE_SIMULATION" and key != NO_OP and not executable:
        reasons.append("OPERATIONS_UNAVAILABLE")
    ready = not reasons
    if key == TECHNICAL and not recalled:
        ready = False
    estimates = []
    if recalled:
        for row in applicability:
            if row.truth != Truth.TRUE:
                continue
            if type(row.value) in (float, int) and type(row.expected) in (float, int):
                if row.operator in {"LT", "LE"} and row.expected > 0:
                    estimates.append(
                        severity(row.value, row.expected, 0, higher_is_healthier=True)
                    )
                elif row.operator in {"GT", "GE"} and 0 <= row.expected < 1:
                    estimates.append(
                        severity(row.value, row.expected, 1, higher_is_healthier=False)
                    )
            elif type(row.value) is bool:
                estimates.append(1.0)
        if not estimates and applicability:
            # A confirmed categorical or binary defect is a declared discrete predicate severity.
            estimates.append(1.0)
    dynamic_mean = payload.get("eb_uplift_mean")
    dynamic_failure = payload.get("neg_fail_rate_30d")
    score = ranker.score(
        ScoreInputs(
            max(estimates) if estimates else None,
            recalled,
            definition["model_attributes"]["edit_cost"],
            definition["hard_constraints"]["max_edit_ratio"],
            float(bool(required_facts)),
            signals.get("ctx.high_traffic", Signal(None)).value is True,
            eb_mean=max(0.0, min(1.0, dynamic_mean))
            if isinstance(dynamic_mean, (float, int))
            else None,
            historical_failure=-dynamic_failure
            if isinstance(dynamic_failure, (float, int))
            else None,
        )
    )
    dynamic_log = (
        None
        if dynamic is None
        else {
            "scope_key": dynamic["scope_key"],
            "feature_version": dynamic["feature_version"],
            "value": payload,
            "available_at": dynamic["available_at"],
            "as_of_ts": dynamic["as_of_ts"],
        }
    )
    candidate = {
        "strategy_id": key,
        "strategy_version": version,
        "lifecycle": state,
        "problem_ids": record["metadata"]["related_problem_ids"],
        "candidate_eligible": recalled,
        "planning_eligible": ready and key != NO_OP and key != TECHNICAL,
        "execution_eligible": False,
        "publication_eligible": False,
        "rejection_reasons": reasons,
        "missing_fact_types": missing,
        "policy_reasons": policy_reasons,
        "authorized_fact_ids": sorted(set().union(*bound.values())),
        "target_block_ids": targets,
        "operations": [
            {
                "operation_id": op["operation_id"],
                "version": op["operation_version"],
                "status": op["implementation_status"],
            }
            for op in ops
        ],
        "required": required,
        "excluded": excluded,
        "conditions": [asdict(r) for r in applicability + exclusions],
        "score": score,
        "dynamic_evidence": dynamic_log,
    }
    if key in {NO_OP, TECHNICAL}:
        return candidate, None
    opt = Option(
        key,
        score["raw_rank_score"],
        definition["graph_relations"]["precedence_rank"],
        int(Decimal(str(definition["hard_constraints"]["max_edit_ratio"])) * 10000),
        record["metadata"]["max_added_chars"],
        int(Decimal(str(definition["model_attributes"]["edit_cost"])) * 10000),
        candidate["planning_eligible"] and score["raw_rank_score"] is not None,
    )
    return candidate, opt


def _relations(
    graph, signals: dict, options: tuple[Option, ...]
) -> tuple[Constraints, set[str]]:
    keys = {option.strategy_id for option in options}
    by_id = {option.strategy_id: option for option in options}
    requires, precedes, excludes, interactions = [], [], [], []
    unknown = set()
    fields = field_registry()
    for edge in graph.edges:
        a, b = edge.source, edge.target
        if not {a, b} <= keys:
            continue
        match = (
            evaluate(edge.condition, signals, fields, [])
            if edge.condition
            else Truth.TRUE
        )
        if match == Truth.UNKNOWN and edge.kind == "REQUIRES":
            unknown.add(b)
        if edge.kind == "SOFT_CONFLICT":
            match = conservative_soft_gate(match, by_id[a].eligible, by_id[b].eligible)
        if match != Truth.TRUE:
            continue
        if edge.kind == "REQUIRES":
            requires.append((a, b))
        elif edge.kind == "PRECEDES":
            precedes.append((a, b))
        elif edge.kind in {"CONFLICTS_WITH", "SOFT_CONFLICT"}:
            excludes.append((a, b))
        elif edge.kind == "SYNERGY":
            interactions.append((a, b, 0.0))
    return Constraints(
        tuple(sorted(requires)),
        tuple(sorted(precedes)),
        tuple(sorted(excludes)),
        tuple(sorted(interactions)),
    ), unknown


def _semantic_rank(relevance: int) -> float | None:
    return min(relevance, 20) / 20 if relevance else None


def _semantic_option(
    result, opt, paragraphs, original, request, profile, tombstones, policy
):
    # The previously frozen predicates and requests remain visible in the record.
    result["frozen_profile_result"] = {
        key: result[key]
        for key in (
            "required",
            "excluded",
            "planning_eligible",
            "missing_fact_types",
            "rejection_reasons",
        )
    }
    strategy = opt.strategy_id
    reasons = list(result["policy_reasons"])
    check = None
    if strategy not in TEMPLATES:
        reasons.append("R4A_TEMPLATE_UNAVAILABLE")
    elif (
        result["lifecycle"] != "S2_CANDIDATE_DSL"
        or result["strategy_version"] != "1.0.0"
        or strategy in tombstones
        or any(
            profile.get(field) is True
            for field in ("protected_genre", "protected_lead", "high_traffic")
        )
    ):
        reasons.append("R4A_ASSET_OR_LIFECYCLE_PROTECTED")
    elif strategy == "STR_CORE_0002" and profile.get("has_structured_summary") is True:
        reasons.append("R4A_EXISTING_SUMMARY")
    elif strategy == "STR_CORE_0002" and policy == SEMANTIC_POLICY:
        reasons.append("R4A_R1_NON_DUPLICATING_SUMMARY_UNAVAILABLE")
    elif request.semantic_query is None:
        reasons.append("R4A_QUERY_REQUIRED")
    else:
        check = inspect_targets(
            opt, paragraphs, request.semantic_query, len(original), policy
        )
        if check.match is None:
            reasons.append("R4A_NO_UNIQUE_RELEVANT_TARGET_WITHIN_BUDGET")
    eligible = not reasons and check is not None and check.match is not None
    relevance, block, changed, added, edit = (
        check.match if eligible else (0, None, 0, 0, 0)
    )
    # Versioned offline heuristic only. Query relevance, not the intent label, ranks targets.
    utility = _semantic_rank(relevance)
    result.update(
        candidate_eligible=eligible,
        planning_eligible=eligible,
        rejection_reasons=reasons,
        missing_fact_types=[],
        authorized_fact_ids=[],
        target_block_ids=[block] if block else [],
        semantic_template=TEMPLATES[strategy].operation_id
        if strategy in TEMPLATES
        else None,
        semantic_relevance=relevance,
        semantic_changed_cap=changed,
        semantic_diagnostics={
            "counters": check.counts if check is not None else {},
            "reasons": check.reasons if check is not None else tuple(reasons),
        },
        score=result["score"]
        | {
            "raw_rank_score": utility,
            "offline_profile": policy,
            "lexical_relevance": relevance,
        },
    )
    return Option(strategy, utility, opt.rank, edit, added, opt.cost, eligible)


def plan(
    db: Connection,
    store: ObjectStore,
    tenant: UUID,
    request: DecisionRequest,
    *,
    ranker: RankerPort | None = None,
) -> dict:
    cfg = policy_config()
    ranker = ranker or ColdStartRanker(cfg)
    at = decision_now(db)
    article = _authorized_article(
        db, tenant, request.project_id, request.article_version_id
    )
    diagnosis, rows = load_snapshot(
        db,
        tenant,
        request.feature_snapshot_id,
        request.article_version_id,
        at,
        research=request.mode == "OFFLINE_SIMULATION",
    )
    query_cluster = None
    query_intent, query_source = (
        request.query_intent,
        ("OFFLINE_CALLER_INTENT" if request.query_intent else "UNAVAILABLE"),
    )
    if request.query_id:
        query = db.execute(
            text("""
            SELECT q.query_cluster_id,c.intent_type FROM geo_core.user_queries q
            JOIN geo_core.query_clusters c ON c.query_cluster_id=q.query_cluster_id AND c.tenant_id=q.tenant_id
            JOIN geo_core.content_portfolios p ON p.portfolio_id=:project AND p.tenant_id=q.tenant_id
            WHERE q.tenant_id=:tenant AND q.query_id=:id AND q.created_at<=:at AND c.created_at<=:at
              AND (c.industry_id IS NULL OR c.industry_id=p.industry_id)
            """),
            {
                "tenant": tenant,
                "project": request.project_id,
                "id": request.query_id,
                "at": at,
            },
        ).one_or_none()
        if query is None:
            raise forbidden()
        query_cluster, query_intent = query
        if request.optimization_mode == open_slots.MODE and not db.scalar(
            text(
                "SELECT geo_core.matches_pilot002_query(:project,:query,:supplied,:at)"
            ),
            {
                "project": request.project_id,
                "query": request.query_id,
                "supplied": request.semantic_query,
                "at": at,
            },
        ):
            raise forbidden()
        query_source = "TENANT_PIT_QUERY_CLUSTER"
    stages = [{"step": 1, "status": "COMPLETE"}]
    corrupt = False
    try:
        original, blocks, freeze_ratio = _verified_document(
            db, store, article, diagnosis, at
        )
    except (StorageError, ValueError, RecursionError):
        corrupt = True
        original, blocks, freeze_ratio = "", [], 0.0
    stages.append(
        {
            "step": 2,
            "status": "BLOCKED" if corrupt else "COMPLETE",
            "source_sha256": diagnosis["document_structure"]["content_sha256"],
            "freeze_ratio": freeze_ratio,
        }
    )
    # AX is observed here. Final routing still observes the higher factual publication guard.
    ax_row = next(
        (
            row
            for row in rows.get("F_AX_01", [])
            if _scope_matches(row["scope"] or {}, request)
        ),
        None,
    )
    ax = (
        ax_row["numeric_value"]
        if ax_row and "numeric_value" in ax_row
        else (
            ax_row["value_jsonb"]["value"]
            if ax_row and ax_row["availability"] == "AVAILABLE"
            else None
        )
    )
    stages.append(
        {"step": 3, "status": "UNOBSERVED" if ax is None else "COMPLETE", "value": ax}
    )
    facts, disputed, expired = _fact_context(db, request.project_id, at, original)
    stages.append(
        {
            "step": 4,
            "status": "COMPLETE",
            "visible_reviewed_facts": len(facts),
            "disputed": disputed,
            "all_relevant_expired": expired,
        }
    )
    features, history = _extract_signals(
        rows, request, {str(row["claim_id"]) for row in facts}
    )
    mask = {key: item["status"] == "AVAILABLE" for key, item in features.items()}
    stages.append({"step": 5, "status": "COMPLETE", "available": sum(mask.values())})
    observed = observe(original, features, blocks, facts)
    profile = observed | _profile(request, original, blocks, disputed)
    context_sources = {key: "WP08_OR_AUTHORIZED_FACT_OBSERVATION" for key in observed}
    open_profile = request.optimization_mode == open_slots.MODE
    if open_profile:
        if not open_research.isolated(db, request.project_id):
            raise forbidden()
        real_context = open_research.observations(
            original, blocks, facts, request.semantic_query
        )
        if profile.get("protected_genre") is True:
            real_context["protected_genre"] = True
        profile.update(real_context)
        context_sources.update(
            dict.fromkeys(real_context, "R1_RETAINED_SOURCE_AND_ISOLATION_ATTESTATION")
        )
    exec001 = request.optimization_mode == "KNOWLEDGE_ENHANCED"
    if (
        exec001
        and db.scalar(
            text("""SELECT project_config->'isolated_unpublished' = 'true'::jsonb
                 FROM geo_core.content_portfolios WHERE portfolio_id=:project"""),
            {"project": request.project_id},
        )
        is True
    ):
        profile["high_traffic"] = False
        context_sources["high_traffic"] = (
            "EXPLICIT_ISOLATED_UNPUBLISHED_PROJECT_ATTESTATION"
        )
    for key in (
        "char_count",
        "has_price",
        "protected_lead",
        "protected_heading",
        "disputed_facts",
        "has_structured_summary",
    ):
        context_sources[key] = "VERIFIED_DOCUMENT_OR_FACT_GATE"
    if request.simulation_context:
        context_sources.update(
            dict.fromkeys(
                request.simulation_context.model_dump(exclude_none=True),
                "OFFLINE_OVERLAY",
            )
        )

    topic, query_alignment = (
        features[key]["value"] for key in ("F_ART_01", "F_QRY_01")
    )
    if isinstance(topic, (int, float)) and isinstance(query_alignment, (int, float)):
        profile["topic_mismatch"] = topic < 0.25 and query_alignment < 0.20
    stages.append({"step": 6, "status": "COMPLETE", "profile": profile})
    graph = read_graph(db)
    records = catalog(db, as_of=at)
    stages.append({"step": 7, "status": "COMPLETE", "inventory": len(records)})
    fields = field_registry()
    signals = {
        name: Signal(
            features[spec.feature_id]["value"],
            features[spec.feature_id]["status"],
            features[spec.feature_id].get("reason"),
            features[spec.feature_id].get("feature_version"),
            features[spec.feature_id].get("scope_key"),
        )
        for name, spec in fields.items()
        if spec.feature_id and spec.component is None
    }
    signals.update(
        {
            f"ctx.{key}": Signal(value)
            for key, value in profile.items()
            if f"ctx.{key}" in fields
        }
    )
    signals["x_art.char_count"] = Signal(len(original))
    signals["query.intent_type"] = Signal(query_intent, reason=query_source)
    grant = (
        experiment_grant(db, tenant, request, at)
        if request.mode == "CONTROLLED_EXPERIMENT"
        else None
    )
    industry = db.scalar(
        text(
            "SELECT industry_id FROM geo_core.content_portfolios WHERE portfolio_id=:id"
        ),
        {"id": request.project_id},
    )
    tombstones, cases = history_at(
        db, tenant, request.platform_id, request.surface_type, industry, at
    )
    original_bytes = original.encode()
    exec_options = {}
    if (
        exec001
        and not corrupt
        and diagnosis["document_structure"]["input_format"] == "markdown"
    ):
        record = raw_record(db, request.article_version_id)
        ir = parse_document(
            original_bytes,
            "markdown",
            version_id=request.article_version_id,
            tenant_id=tenant,
            source_uri=record.raw_object_uri,
            parser_version=diagnosis["document_structure"]["parser_version"],
        )
        if edit := exec001_source.summary(original_bytes, ir, blocks):
            exec_options[exec001_source.SUMMARY] = (edit, [])
        numeric_options = []
        for fact in facts:
            if fact["numeric_payload"].get("attribute") != "condition_spec":
                continue
            quote = fact["evidence_text"] or ""
            ref = fact["numeric_payload"] | {
                "entity_key": fact["entity_key"],
                "source_tier": fact["source_tier"],
                "source_article_version_id": str(fact["article_version_id"]),
                "claim_id": str(fact["claim_id"]),
                "evidence_sha256": sha256(quote.encode()).hexdigest(),
            }
            root = workflow_root(db, request.article_version_id)
            if edit := exec001_source.numeric(
                original_bytes,
                ir,
                blocks,
                ref,
                quote,
                retained_origin=str(root) if root else None,
            ):
                numeric_options.append((edit, [ref["claim_id"]]))
        if len(numeric_options) == 1:
            exec_options[exec001_source.NUMERIC] = numeric_options[0]
    source_profile = request.optimization_mode == "SOURCE_PRESERVING"
    semantic_profile = request.optimization_mode == "SOURCE_SEMANTIC"
    semantic_policy = (
        LEGACY_POLICY if request.semantic_legacy_replay else SEMANTIC_POLICY
    )
    semantic_paragraphs = []
    if semantic_profile and not corrupt:
        structure = diagnosis["document_structure"]
        if (
            structure["parser_version"] == "wp08-ir-3"
            and structure["input_format"] == "markdown"
        ):
            semantic_paragraphs = [
                (
                    block["block_id"],
                    original_bytes[block["byte_start"] : block["byte_end"]].decode(),
                    block["frozen"],
                )
                for block in blocks
                if block["type"] == "PARAGRAPH"
            ]
    open_blocks = blocks
    if (
        open_profile
        and not corrupt
        and diagnosis["document_structure"]["input_format"] == "markdown"
    ):
        from geo.decision.plan_builder import block_map

        ir = parse_document(
            original_bytes,
            "markdown",
            version_id=request.article_version_id,
            tenant_id=tenant,
            source_uri=raw_record(db, request.article_version_id).raw_object_uri,
            parser_version=diagnosis["document_structure"]["parser_version"],
        )
        # R1 and WP11 use the same ancestor and adjacency protection.
        if diagnosis["document_structure"]["input_format"] == "markdown":
            mapped = block_map(ir, blocks)
            by_key = {row["block_id"]: row for row in mapped}
            protected_parents = set()
            for row in mapped:
                if row["access"] != "FROZEN":
                    continue
                parent = row["parent_block_id"]
                while parent:
                    protected_parents.add(parent)
                    parent = by_key[parent]["parent_block_id"]
            open_blocks = [
                row
                | {
                    "frozen": by_key[row["block_id"]]["access"] == "FROZEN",
                    "r1_parent_of_freeze": row["block_id"] in protected_parents,
                }
                for row in blocks
            ]
    layout_targets = {}
    if source_profile and not corrupt:
        ir_snapshot = diagnosis["document_structure"]
        if (
            ir_snapshot["parser_version"] == "wp08-ir-3"
            and ir_snapshot["input_format"] == "markdown"
        ):
            for block in blocks:
                if block["type"] != "PARAGRAPH" or block["frozen"]:
                    continue
                start, end = block["byte_start"], block["byte_end"]
                # Use verified UTF-8 offsets, never fuzzy text search.
                text_slice = original_bytes[start:end].decode()
                if layout := structure_audience(text_slice):
                    layout_targets[block["block_id"]] = layout["inserted_chars"]
    reports, options = [], []
    for record in records:
        result, opt = _candidate(
            db,
            record,
            tenant,
            request,
            at,
            grant,
            signals,
            facts,
            blocks,
            original,
            tombstones,
            cfg,
            history.get((record["strategy_id"], record["strategy_version"])),
            ranker,
        )
        if source_profile and opt is not None:
            result["frozen_profile_result"] = {
                k: result[k]
                for k in (
                    "required",
                    "excluded",
                    "candidate_eligible",
                    "planning_eligible",
                    "rejection_reasons",
                    "missing_fact_types",
                    "target_block_ids",
                )
            }
            eligible = False
            if result["strategy_id"] == AUDIENCE_STRATEGY:
                reasons = list(result["policy_reasons"])
                if (
                    result["lifecycle"] != "S2_CANDIDATE_DSL"
                    or result["strategy_version"] != "1.0.0"
                ):
                    reasons.append("R3_ISOLATED_LIFECYCLE_GUARD")
                if AUDIENCE_STRATEGY in tombstones:
                    reasons.append("NEGATIVE_TOMBSTONE")
                if len(layout_targets) != 1:
                    reasons.append("R3_UNIQUE_SAFE_AUDIENCE_REQUIRED")
                added = next(iter(layout_targets.values()), 0)
                if (
                    not 0 < added <= opt.added
                    or added * 10000 > len(original) * opt.edit
                ):
                    reasons.append("R3_LAYOUT_BUDGET")
                eligible = not reasons
                score = ranker.score(
                    ScoreInputs(
                        1.0 if eligible else None,
                        eligible,
                        record["definition"]["model_attributes"]["edit_cost"],
                        record["definition"]["hard_constraints"]["max_edit_ratio"],
                        0.0,
                        signals.get("ctx.high_traffic", Signal(None)).value is True,
                    )
                )
                result.update(
                    candidate_eligible=eligible,
                    required=Truth.TRUE if eligible else Truth.UNKNOWN,
                    excluded=Truth.FALSE if eligible else Truth.UNKNOWN,
                    rejection_reasons=reasons,
                    missing_fact_types=[],
                    authorized_fact_ids=[],
                    target_block_ids=list(layout_targets) if eligible else [],
                    score=score,
                    operation_profile=AUDIENCE_POLICY,
                )
                opt = Option(
                    opt.strategy_id,
                    score["raw_rank_score"],
                    opt.rank,
                    opt.edit,
                    added,
                    opt.cost,
                    eligible,
                )
            else:
                opt = Option(**(asdict(opt) | {"eligible": False}))
                result["rejection_reasons"] = [
                    *result["rejection_reasons"],
                    "R3_PROFILE_OPERATION_UNAVAILABLE",
                ]
            result["planning_eligible"] = eligible
        if semantic_profile and opt is not None:
            opt = _semantic_option(
                result,
                opt,
                semantic_paragraphs,
                original,
                request,
                profile,
                tombstones,
                semantic_policy,
            )
        if open_profile and opt is not None:
            opt = open_research.operation_option(
                result,
                opt,
                open_blocks,
                original_bytes,
                facts,
                not corrupt
                and diagnosis["document_structure"]["input_format"] == "markdown"
                and diagnosis["document_structure"]["parser_version"] == "wp08-ir-3",
                request.semantic_query,
            )
        if exec001 and opt is not None:
            strategy = result["strategy_id"]
            edit, citations = exec_options.get(strategy, (None, []))
            reasons = result["rejection_reasons"]
            if strategy not in exec001_source.OPS:
                result["candidate_eligible"] = False
                reasons.append("EXEC001_RECIPE_UNAVAILABLE")
            elif result["lifecycle"] != "S2_CANDIDATE_DSL":
                reasons.append("EXEC001_ISOLATED_LIFECYCLE_GUARD")
            elif edit is None:
                reasons.append("EXEC001_SAFE_UNIQUE_SOURCE_BINDING_REQUIRED")
            elif edit.key not in result["target_block_ids"] or not set(
                citations
            ) <= set(result["authorized_fact_ids"]):
                reasons.append("EXEC001_TARGET_OR_FACT_OUTSIDE_DECISION")
            else:
                amount = measure(edit.before, edit.after)
                basis_points = (amount.changed * 10000 + len(original) - 1) // len(
                    original
                )
                if amount.added > opt.added or basis_points > opt.edit:
                    reasons.append("EXEC001_BUDGET")
                else:
                    result.update(
                        target_block_ids=[edit.key],
                        authorized_fact_ids=citations,
                        exec001_changed=amount.changed,
                        operation_profile=exec001_source.PROFILE,
                    )
                    opt = Option(
                        **(asdict(opt) | {"edit": basis_points, "added": amount.added})
                    )
            result["planning_eligible"] = opt.eligible and not reasons
            opt = Option(**(asdict(opt) | {"eligible": result["planning_eligible"]}))
        reports.append(result)
        if opt is not None:
            options.append(opt)
    stages.append(
        {
            "step": 8,
            "status": "COMPLETE",
            "matched": sum(item["candidate_eligible"] for item in reports),
        }
    )
    missing = sorted(
        {
            kind
            for item in reports
            if item["candidate_eligible"]
            for kind in item["missing_fact_types"]
        }
    )
    fact_stage = {"step": 9, "status": "COMPLETE", "missing_fact_types": missing}
    stages.append(fact_stage)
    stages.append(
        {
            "step": 10,
            "status": "COMPLETE",
            "tombstones": tombstones,
            "historical_case_ids": cases,
            "case_mode": "SCOPED_METADATA_ONLY"
            if cases
            else "NO_VISIBLE_SETTLED_CASES",
        }
    )
    stages.append(
        {"step": 11, "status": "COMPLETE", "score_type": "HEURISTIC_NON_CAUSAL"}
    )
    stages.append(
        {
            "step": 12,
            "status": "COMPLETE",
            "decision_mechanism": "deterministic_rule",
            "exploration_prob": None,
        }
    )
    limits = request.budget
    budget = Budget(
        limits.steps,
        min(
            limits.edit_basis_points,
            cfg["budget"]["protected_edit"]
            if profile.get("high_traffic") is True
            else cfg["budget"]["edit"],
        ),
        limits.added_chars,
        limits.cost_cny_1e4,
    )
    signals["ctx.same_target_block"] = overlap_signal(reports)
    constraint, unknown = _relations(graph, signals, tuple(options))
    if semantic_profile or exec001 or open_profile:
        by_target = defaultdict(list)
        for item in reports:
            if item["planning_eligible"]:
                by_target[item["target_block_ids"][0]].append(item["strategy_id"])
        exclusions = set(constraint.excludes)
        for keys in by_target.values():
            exclusions.update(combinations(sorted(keys), 2))
        constraint = Constraints(
            **(asdict(constraint) | {"excludes": tuple(sorted(exclusions))})
        )
    if unknown:
        options = [
            Option(**(asdict(option) | {"eligible": False}))
            if option.strategy_id in unknown
            else option
            for option in options
        ]
        for item in reports:
            if item["strategy_id"] in unknown:
                item["planning_eligible"] = False
                item["rejection_reasons"].append("RELATION_CONTEXT_UNKNOWN")
    task_facts_missing = (
        not source_profile
        and not semantic_profile
        and not open_profile
        and bool(missing)
        and not any(option.eligible for option in options)
    )
    fact_stage.update(
        {
            "candidate_fact_requests": {
                item["strategy_id"]: item["missing_fact_types"]
                for item in reports
                if item["candidate_eligible"] and item["missing_fact_types"]
            },
            "blocks_task_for_missing_facts": task_facts_missing,
        }
    )
    hard = preflight(
        corrupt=corrupt,
        disputed=disputed,
        all_facts_expired=expired,
        ax=ax,
        freeze_ratio=freeze_ratio,
        facts_missing=task_facts_missing,
        profile=profile,
    )
    if not hard and request.mode == "CONTROLLED_EXPERIMENT" and grant is None:
        hard = Disposition(
            ActionType.HOLD_PUBLISH, "EXPERIMENT_APPROVAL_OR_PREREGISTRATION_MISSING"
        )
    if not hard and request.mode == "PRODUCTION":
        hard = Disposition(
            ActionType.HOLD_PUBLISH, "PRODUCTION_RANKER_AND_EXECUTORS_NOT_APPROVED"
        )
    if hard:
        disposition = hard
        solver = {
            "status": "NOT_RUN",
            "reason": hard.reason,
            "selected": [],
            "objective": None,
            "best_bound": None,
        }
    else:
        solver = optimize(
            tuple(options), budget, constraint, timeout=cfg["timeout_seconds"]
        )
        solver["eligible_count"] = sum(option.eligible for option in options)
        solver["selected_edit_basis_points"] = sum(
            option.edit
            for option in options
            if option.strategy_id in solver["selected"]
        )
        if profile.get("restructure_needed") is True:
            profile["restructure_needed"] = len(
                {
                    pid
                    for item in reports
                    if item["candidate_eligible"]
                    for pid in item["problem_ids"]
                }
            ) >= 4 and any(
                row["source_tier"] in {"A", "B"} and row["entity_key"] in original
                for row in facts
            )
        disposition = finish(solver["selected"], solver, profile)
    stages.append({"step": 13, "status": solver["status"]})
    selected = (
        solver["selected"] if disposition.action != ActionType.HOLD_PUBLISH else []
    )
    by_id = {option.strategy_id: option for option in options}
    rejected = []
    for item in reports:
        key = item["strategy_id"]
        if key in selected:
            continue
        reason = item["rejection_reasons"] or (
            [hard.reason]
            if hard
            else omission_reasons(
                by_id[key], tuple(options), selected, budget, constraint
            )
            if key in by_id
            else ["SPECIAL_ACTION_OUTSIDE_SOLVER"]
        )
        rejected.append(
            {
                "strategy_id": key,
                "strategy_version": item["strategy_version"],
                "reasons": reason,
                "heuristic_score": item["score"]["raw_rank_score"],
            }
        )
    decided_ids = {
        claim
        for item in reports
        if item["strategy_id"] in selected
        for claim in item["authorized_fact_ids"]
    }
    stages.append({"step": 14, "status": "COMPLETE", "handoff": "WP11_DECISION_INPUT"})
    failure_codes = []
    if disposition.action in {ActionType.HOLD_PUBLISH, ActionType.REJECT_UNRECOVERABLE}:
        failure_codes = [disposition.reason]
    return {
        "decision_id": str(uuid4()),
        "trace_id": str(uuid4()),
        "tenant_id": str(tenant),
        "project_id": str(request.project_id),
        "article_version_id": str(request.article_version_id),
        "source_article_id": str(article.source_article_id),
        "root_family_id": str(article.root_family_id),
        "feature_snapshot_id": str(request.feature_snapshot_id),
        "feature_version": manifest()["manifest_version"],
        "manifest_sha256": manifest()["content_sha256"],
        "feature_availability_mask": mask,
        "features": features,
        "as_of_ts": diagnosis["decided_at"],
        "decision_timestamp": at,
        "platform_id": request.platform_id,
        "surface_type": request.surface_type,
        "platform_epoch_id": None,
        "query_id": request.query_id,
        "query_cluster_id": query_cluster,
        "query_intent_type": query_intent,
        "context_supply": {
            **{
                f"ctx.{key}": {
                    "value": value,
                    "source": context_sources.get(key, "DERIVED"),
                }
                for key, value in profile.items()
            },
            "ctx.same_target_block": {
                "value": signals["ctx.same_target_block"].value,
                "source": signals["ctx.same_target_block"].reason,
            },
            "query.intent_type": {"value": query_intent, "source": query_source},
        },
        "mode": request.mode,
        **(
            {
                "operation_profile": exec001_source.PROFILE,
                "exec001_parser_version": diagnosis["document_structure"][
                    "parser_version"
                ],
            }
            if exec001
            else {}
        ),
        **({"operation_profile": AUDIENCE_POLICY} if source_profile else {}),
        **(
            {
                "operation_profile": open_slots.PROFILE,
                "semantic_query_sha256": sha256(
                    request.semantic_query.encode()
                ).hexdigest(),
            }
            if open_profile
            else {}
        ),
        **(
            {
                "operation_profile": semantic_policy,
                "semantic_query_sha256": sha256(
                    (request.semantic_query or "").encode()
                ).hexdigest(),
            }
            if semantic_profile
            else {}
        ),
        "simulation_context": request.simulation_context.model_dump(exclude_none=True)
        if request.simulation_context
        else None,
        "strategy_version": {
            item["strategy_id"]: item["strategy_version"] for item in reports
        },
        "candidate_strategy_pool": reports,
        "selected_strategies": selected,
        "unselected_strategies": rejected,
        "rejection_reasons": {
            item["strategy_id"]: item["reasons"] for item in rejected
        },
        "score_breakdown": {item["strategy_id"]: item["score"] for item in reports},
        "interaction_terms": list(constraint.interactions),
        "constraint_snapshot": asdict(constraint),
        "budget_snapshot": asdict(budget),
        "solver": solver,
        "solver_status": solver["status"],
        "solver_version": solver.get("solver_version"),
        "solver_inputs": [asdict(option) for option in options],
        "decision_mechanism": "deterministic_rule",
        "exploration_prob": None,
        "experiment_id": request.experiment_id if grant else None,
        "experiment_version": request.experiment_version if grant else None,
        "experiment_arm": grant["arm"] if grant else None,
        "experiment_approval": grant,
        "policy_version": cfg["version"],
        "policy_snapshot": cfg,
        "policy_sha256": sha256(
            json.dumps(cfg, sort_keys=True, separators=(",", ":")).encode()
        ).hexdigest(),
        "action": disposition.action,
        "special_action_strategy": TECHNICAL
        if disposition.action == ActionType.AX_FIX_ONLY
        else NO_OP
        if disposition.action == ActionType.NO_OP
        else None,
        "reason": disposition.reason,
        "failure_codes": failure_codes,
        "candidate_eligible": any(
            item["candidate_eligible"] and item["strategy_id"] != NO_OP
            for item in reports
        ),
        "planning_eligible": bool(selected)
        or disposition.action == ActionType.AX_FIX_ONLY,
        "execution_eligible": False,
        "publication_eligible": False,
        "original_preserved": True,
        "manual_review_required": disposition.action
        not in {ActionType.NO_OP, ActionType.REQUEST_MISSING_FACTS},
        "missing_fact_requests": missing,
        "authorized_fact_ids": sorted(decided_ids),
        "blocking_reasons": sorted(
            set(failure_codes) | ({"EXECUTION_AND_PUBLICATION_NOT_AUTHORIZED"})
        ),
        "document_blocks": blocks,
        "problem_diagnoses": [
            {
                "strategy_id": item["strategy_id"],
                "problem_ids": item["problem_ids"],
                "severity": item["score"]["applied"]["severity"],
                "target_block_ids": item["target_block_ids"],
                "status": item["required"],
            }
            for item in reports
            if item["strategy_id"] != NO_OP and item["required"] != Truth.FALSE
        ],
        "stages": stages,
        "execution": None,
        "publication": None,
        "feedback": None,
    }


def authorize_replay(db: Connection, tenant: UUID, report: dict) -> None:
    _authorized_article(
        db, tenant, UUID(report["project_id"]), UUID(report["article_version_id"])
    )
    refs = set(report["authorized_fact_ids"])
    for entry in report["features"].values():
        refs.update(entry.get("fact_ids", []))
    for candidate in report["candidate_strategy_pool"]:
        refs.update(candidate["authorized_fact_ids"])
    if refs:
        allowed = {
            str(row["claim_id"])
            for row in facts_at(
                db,
                UUID(report["project_id"]),
                datetime.fromisoformat(report["decision_timestamp"]),
            )
        }
        if not refs <= allowed:
            raise ContentError(
                409,
                "ERR_DECISION_EVIDENCE_REVOKED",
                "Decision evidence is no longer accessible.",
            )


def replay(report: dict) -> dict:
    ranker = ColdStartRanker(report["policy_snapshot"])
    scores_match = all(
        (
            _semantic_rank(score["lexical_relevance"])
            if "offline_profile" in score
            else ranker.score(ScoreInputs(**score["historical_observations"]))[
                "raw_rank_score"
            ]
        )
        == score["raw_rank_score"]
        for score in report["score_breakdown"].values()
    )
    if report["solver_status"] == "NOT_RUN":
        return {
            "status": "NOT_RUN",
            "reason": report["reason"],
            "matches": scores_match,
            "scores_match": scores_match,
        }
    current = optimize(
        tuple(Option(**row) for row in report["solver_inputs"]),
        Budget(**report["budget_snapshot"]),
        Constraints(**report["constraint_snapshot"]),
        timeout=report["policy_snapshot"]["timeout_seconds"],
    )
    before = report["solver"]
    fields = ("status", "selected", "objective", "best_bound")
    return {
        "original": {key: before[key] for key in fields},
        "recomputed": current,
        "matches": scores_match and all(before[key] == current[key] for key in fields),
        "scores_match": scores_match,
        "same_solver_version": before["solver_version"] == current["solver_version"],
    }
