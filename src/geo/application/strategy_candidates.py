"""Candidate explanations backed by typed WP08 features; no ranking or editing."""

from dataclasses import asdict, dataclass
from datetime import datetime
from uuid import UUID

from sqlalchemy.engine import Connection, RowMapping

from geo.application.article_diagnosis import facts_at
from geo.application.content_errors import forbidden
from geo.domain.state_machines import StrategyLifecycle
from geo.features.scope import Computation, FeatureScope
from geo.infrastructure.db.repos.article_repo import get_version
from geo.infrastructure.db.repos.feature_pit import read_scoped_feature
from geo.infrastructure.db.repos.strategy_repo import (
    catalog,
    operations_for,
    project_approvals,
    read_graph,
    read_policy,
)
from geo.shared.contracts.enums import ActionType
from geo.strategies.evidence import EvidenceReference, production_evidence
from geo.strategies.lifecycle import freshness, production_state
from geo.strategies.loader import NO_OP
from geo.strategies.predicates import (
    Signal,
    Truth,
    conjunction,
    disjunction,
    evaluate,
    field_registry,
)


@dataclass(frozen=True)
class FeatureRead:
    field: str
    version: str
    scope: FeatureScope
    computation: Computation


@dataclass(frozen=True)
class FactGrant:
    tenant_id: UUID
    project_id: UUID
    fact_type: str
    claim_id: UUID
    source_tier: str
    available_at: datetime
    valid_from: datetime
    valid_until: datetime | None = None
    revoked: bool = False
    approved: bool = False


@dataclass(frozen=True)
class CandidateContext:
    tenant_id: UUID
    project_id: UUID
    article_version_id: UUID
    platform_id: str
    model_version: str | None
    decided_at: datetime
    research: bool = False
    edits_safe: bool = False
    facts: tuple[FactGrant, ...] = ()
    evidence: tuple[EvidenceReference, ...] = ()

    def __post_init__(self):
        if self.decided_at.utcoffset() is None:
            raise ValueError("Decision time must have a timezone.")


def _fact_requirements(
    context: CandidateContext, definition: dict, verified_claims: dict[UUID, str]
) -> list[str]:
    tiers = {"A": 0, "B": 1, "C": 2, "D": 3, "NONE": 4}
    cutoff = context.decided_at
    qualified = {
        fact.fact_type
        for fact in context.facts
        if (
            (fact.tenant_id, fact.project_id) == (context.tenant_id, context.project_id)
            and fact.approved
            and not fact.revoked
            and fact.source_tier in {"A", "B", "C", "D"}
            and verified_claims.get(fact.claim_id) == fact.source_tier
            and fact.available_at.utcoffset() is not None
            and fact.valid_from.utcoffset() is not None
            and fact.available_at <= cutoff
            and fact.valid_from <= cutoff
            and (
                fact.valid_until is None
                or (
                    fact.valid_until.utcoffset() is not None
                    and cutoff < fact.valid_until
                )
            )
            and tiers[fact.source_tier] <= tiers[definition["min_source_tier"]]
        )
    }
    return sorted(set(definition["required_fact_types"]) - qualified)


def load_signals(
    db: Connection,
    context: CandidateContext,
    reads: tuple[FeatureRead, ...],
    trusted: dict[str, Signal],
) -> dict[str, Signal]:
    fields = field_registry()
    article = get_version(db, context.article_version_id)
    if (article.tenant_id, article.project_id) != (
        context.tenant_id,
        context.project_id,
    ):
        raise forbidden()
    if article.updated_at > context.decided_at:
        raise ValueError("Article version was not available at the decision time.")
    if any(key not in fields or fields[key].feature_id is not None for key in trusted):
        raise ValueError(
            "Trusted context cannot override a registered article feature."
        )
    signals = {
        **trusted,
        "ctx.char_count": Signal(len(article.content_markdown)),
        "x_art.char_count": Signal(len(article.content_markdown)),
    }
    snapshots: dict[tuple[str, str, FeatureScope, Computation], RowMapping | None] = {}
    dynamic_identity = None
    for item in reads:
        if item.field in signals:
            raise ValueError("A field cannot use multiple feature snapshots.")
        spec = fields.get(item.field)
        if (
            spec is None
            or spec.feature_id is None
            or item.scope.project_id != context.project_id
            or (
                item.scope.platform_id is not None
                and item.scope.platform_id != context.platform_id
            )
        ):
            raise ValueError("Feature scope conflicts with this decision.")
        identity = (spec.feature_id, item.version, item.scope, item.computation)
        if spec.component is not None:
            if dynamic_identity is not None and dynamic_identity != identity:
                raise ValueError(
                    "Dynamic evidence components require the same scoped snapshot."
                )
            dynamic_identity = identity
        if identity not in snapshots:
            snapshots[identity] = read_scoped_feature(
                db,
                tenant_id=context.tenant_id,
                article_version_id=context.article_version_id,
                feature_id=spec.feature_id,
                feature_version=item.version,
                scope=item.scope,
                computation=item.computation,
                decided_at=context.decided_at,
                research=context.research,
            )
        row = snapshots[identity]
        if row is None:
            signals[item.field] = Signal(
                None, "MISSING", "NO_VISIBLE_VERSIONED_FEATURE", item.version
            )
            continue
        payload = row["value_jsonb"]
        value = payload["value"]
        if spec.component is not None and isinstance(value, dict):
            value = value.get(spec.component)
        signals[item.field] = Signal(
            value,
            row["availability"],
            payload.get("reason"),
            row["feature_version"],
            row["scope_key"],
        )
    return signals


def evaluate_catalog(
    db: Connection,
    context: CandidateContext,
    reads: tuple[FeatureRead, ...],
    trusted: dict[str, Signal],
    identifiers: tuple[str, ...] = (),
) -> list[dict]:
    signals = load_signals(db, context, reads, trusted)
    fields = field_registry()
    dynamic_scope = next(
        (item.scope for item in reads if fields[item.field].component is not None), None
    )
    graph = read_graph(db)
    verified_claims = (
        {
            row["claim_id"]: row["source_tier"]
            for row in facts_at(db, context.project_id, context.decided_at)
        }
        if context.facts
        else {}
    )
    approval_keys = (
        project_approvals(db, context.platform_id, context.decided_at)
        if context.evidence
        else set()
    )
    trusted_evidence = tuple(
        item
        for item in context.evidence
        if (
            item.strategy_id,
            item.strategy_version,
            item.project_approval_id,
            item.project_experiment_id,
        )
        in approval_keys
    )
    reports = []
    for record in catalog(db, as_of=context.decided_at):
        key = record["strategy_id"]
        if identifiers and key not in identifiers:
            continue
        version, definition = record["strategy_version"], record["definition"]
        candidate_signals = signals
        if dynamic_scope is not None and (
            dynamic_scope.strategy_id,
            dynamic_scope.strategy_version,
        ) != (key, version):
            candidate_signals = {
                field: signal
                for field, signal in signals.items()
                if fields[field].component is None
            }
        state = StrategyLifecycle(record["lifecycle_status"])
        checks = definition["conditions"]
        required_trace, exclusion_trace = [], []
        required = conjunction(
            [
                evaluate(node, candidate_signals, fields, required_trace)
                for node in checks["applicable_all"]
            ]
        )
        excluded = disjunction(
            [
                evaluate(node, candidate_signals, fields, exclusion_trace)
                for node in checks["exclusion_any"]
            ]
        )
        operations = operations_for(db, key, version)
        reasons = []
        if required != Truth.TRUE:
            reasons.append(
                "REQUIRED_CONDITION_UNKNOWN"
                if required == Truth.UNKNOWN
                else "REQUIRED_CONDITION_FALSE"
            )
        if excluded != Truth.FALSE:
            reasons.append(
                "EXCLUSION_CONDITION_UNKNOWN"
                if excluded == Truth.UNKNOWN
                else "EXCLUSION_TRIGGERED"
            )
        missing_facts = _fact_requirements(
            context, definition["fact_requirements"], verified_claims
        )
        if missing_facts:
            reasons.append("AUTHORIZED_FACTS_MISSING")
        if (
            key != NO_OP
            and not context.edits_safe
            and not definition["model_attributes"]["is_technical_only"]
        ):
            reasons.append("FROZEN_SCOPE_NOT_VERIFIED")
        policy = read_policy(
            db, context.tenant_id, key, version, context.platform_id, context.decided_at
        )
        policy_reasons = (
            ("NO_PLATFORM_AUTHORIZATION",)
            if policy is None
            else freshness(policy, context.decided_at, context.model_version)
        )
        verified = production_evidence(
            trusted_evidence, key, version, context.platform_id, context.decided_at
        )
        gated = key == NO_OP
        production_reasons = list(policy_reasons)
        if not production_state(state):
            production_reasons.append("LIFECYCLE_NOT_PRODUCTION")
        if not verified:
            production_reasons.append("NO_APPROVED_PROJECT_EVIDENCE")
        unavailable = [
            op["operation_id"]
            for op in operations
            if op["implementation_status"] == "DEFINITION_ONLY"
        ]
        if unavailable:
            production_reasons.append("OPERATIONS_UNAVAILABLE")
        invalid_states = {
            StrategyLifecycle.S12_RETIRED_NEGATIVE,
            StrategyLifecycle.S13_DORMANT_ARCHIVE,
        }
        conflicts = sorted(
            edge.target if edge.source == key else edge.source
            for edge in graph.edges
            if edge.kind == "CONFLICTS_WITH" and key in {edge.source, edge.target}
        )
        reports.append(
            {
                "strategy_id": key,
                "version": version,
                "name": record["strategy_name"],
                "input_features": {
                    row.field: asdict(row) for row in required_trace + exclusion_trace
                },
                "problem_id": record["metadata"]["problem_id"],
                "research_problem_ids": record["metadata"]["related_problem_ids"],
                "required_result": required,
                "exclusion_result": excluded,
                "required_trace": [asdict(row) for row in required_trace],
                "exclusion_trace": [asdict(row) for row in exclusion_trace],
                "recalled": required == Truth.TRUE and excluded == Truth.FALSE,
                "offline_candidate": context.research
                and not reasons
                and state not in invalid_states
                and not (policy is not None and policy_reasons),
                "conflicts": conflicts,
                "prerequisites": sorted(graph.prerequisites(key, candidate_signals)),
                "operations": [op["operation_id"] for op in operations],
                "unavailable_operations": unavailable,
                "lifecycle": state,
                "evidence": "PROJECT_APPROVED"
                if verified
                else record["research_evidence"]["kind"],
                "system_no_change": gated,
                "production_execution": not gated
                and not reasons
                and not production_reasons,
                "action_hint": ActionType.REQUEST_MISSING_FACTS
                if missing_facts and required == Truth.TRUE and excluded == Truth.FALSE
                else None,
                "missing_fact_types": missing_facts,
                "reasons": reasons,
                "production_reasons": production_reasons,
            }
        )
    return reports
