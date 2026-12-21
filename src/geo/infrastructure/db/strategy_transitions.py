"""Transactional strategy approval queries and audit writes for trusted maintenance."""

import json
from dataclasses import dataclass
from uuid import UUID, uuid4

from sqlalchemy import text
from sqlalchemy.engine import Connection, Engine, RowMapping

from geo.domain.state_machines import (
    TRANSITIONS,
    StrategyLifecycle,
    TransitionEvidence,
    validate_transition,
)
from geo.shared.contracts.enums import ENUM_REGISTRY_VERSION, EvidenceLevel


@dataclass(frozen=True)
class StrategyTransitionRequest:
    strategy_id: str
    strategy_version: str
    target_status: str
    actor_id: str
    trace_id: UUID
    evidence_id: UUID | None


@dataclass(frozen=True)
class StrategyTransitionResult:
    audit_id: UUID
    applied: bool
    error_code: str | None


def _lookup_experiments(
    connection: Connection, evidence: RowMapping
) -> tuple[dict[str, dict[str, str | None]], dict[str, UUID]]:
    snapshots: dict[str, dict[str, str | None]] = {}
    verified: dict[str, UUID] = {}
    for level in ("L1", "L2", "L3"):
        experiment_id = evidence[f"{level.lower()}_experiment_id"]
        if experiment_id is None:
            continue
        row = (
            connection.execute(
                text("""SELECT attribution_status, preregistration_hash, prereg_config_jsonb
                    FROM geo_core.controlled_experiments
                    WHERE experiment_id = :experiment_id FOR SHARE"""),
                {"experiment_id": experiment_id},
            )
            .mappings()
            .one()
        )
        config = row["prereg_config_jsonb"]
        version = evidence["experiment_versions"].get(level)
        observed_version = (
            config.get("experiment_version") if isinstance(config, dict) else None
        )
        snapshots[level] = {
            "experiment_id": str(experiment_id),
            "experiment_version": version,
            "observed_experiment_version": observed_version,
            "attribution_status": row["attribution_status"],
            "preregistration_hash": row["preregistration_hash"],
        }
        if (
            isinstance(version, str)
            and version.strip()
            and isinstance(config, dict)
            and observed_version == version
            and config.get("experiment_level") == level
            and config.get("evidence_origin") == "project"
            and config.get("treatment_strategy_id") == evidence["strategy_id"]
            and config.get("treatment_version") == evidence["strategy_version"]
            and row["attribution_status"] == "VERIFIED"
            and (level != "L3" or row["preregistration_hash"] is not None)
        ):
            verified[level] = experiment_id
    return snapshots, verified


def apply_strategy_transition(
    engine: Engine, request: StrategyTransitionRequest
) -> StrategyTransitionResult:
    """Commit a strategy update and its audit together, or commit a rejected attempt."""
    strategy = {
        "strategy_id": request.strategy_id,
        "strategy_version": request.strategy_version,
    }
    audit_id = uuid4()

    with engine.begin() as connection:
        current = connection.scalar(
            text("""SELECT lifecycle_status FROM geo_core.geo_strategies
                    WHERE strategy_id = :strategy_id AND strategy_version = :strategy_version
                    FOR UPDATE"""),
            strategy,
        )
        evidence = (
            connection.execute(
                text("""SELECT *, approved_at <= now() AS approval_effective
                    FROM geo_core.strategy_transition_evidence
                    WHERE evidence_id = :evidence_id FOR SHARE"""),
                {"evidence_id": request.evidence_id},
            )
            .mappings()
            .one_or_none()
        )
        detail = {
            **strategy,
            "enum_registry_version": ENUM_REGISTRY_VERSION,
            "old_status": current,
            "new_status": request.target_status,
            "evidence_id": str(request.evidence_id) if request.evidence_id else None,
            "evidence_level": None,
            "approval": None,
            "experiments": {},
        }
        error = None
        verified: dict[str, UUID] = {}
        if evidence is not None:
            snapshots, verified = _lookup_experiments(connection, evidence)
            detail.update(
                evidence_level=evidence["evidence_level"],
                approval={
                    "approval_id": str(evidence["approval_id"]),
                    "approver_id": evidence["approver_id"],
                    "approved_at": evidence["approved_at"].isoformat(),
                    "evidence_uri": evidence["evidence_uri"],
                },
                experiments=snapshots,
            )

        try:
            target = StrategyLifecycle(request.target_status)
        except ValueError:
            error = "ERR_UNKNOWN_STRATEGY_STATUS"

        if current is None:
            error = "ERR_STRATEGY_VERSION_NOT_FOUND"
        elif error is None:
            source = StrategyLifecycle(current)
            if target not in TRANSITIONS[source]:
                error = "ERR_ILLEGAL_STRATEGY_TRANSITION"
            elif evidence is None:
                error = "ERR_TRANSITION_EVIDENCE_MISSING"
            elif (
                evidence["strategy_id"] != request.strategy_id
                or evidence["strategy_version"] != request.strategy_version
                or evidence["old_status"] != source
                or evidence["new_status"] != target
                or not evidence["approval_effective"]
                or len(verified) != len(detail["experiments"])
            ):
                error = "ERR_TRANSITION_EVIDENCE_MISMATCH"
            elif (
                target == StrategyLifecycle.S5_SIM_RAG_L2
                and evidence["evidence_level"] in {EvidenceLevel.E0, EvidenceLevel.E1}
            ) or (
                target == StrategyLifecycle.S6_LIVE_RCT_L3
                and evidence["evidence_level"]
                not in {EvidenceLevel.E3, EvidenceLevel.E4}
            ):
                error = "ERR_TRANSITION_EVIDENCE_INSUFFICIENT"
            elif connection.scalar(
                text("""SELECT EXISTS (
                SELECT 1 FROM geo_core.audit_logs WHERE action_type = 'STRATEGY_TRANSITION'
                AND detail_jsonb->>'outcome' = 'APPLIED'
                AND detail_jsonb->>'evidence_id' = :evidence_id
            )"""),
                {"evidence_id": str(request.evidence_id)},
            ):
                error = "ERR_TRANSITION_EVIDENCE_CONSUMED"
            else:
                approved = TransitionEvidence(
                    decision_id=evidence["evidence_id"],
                    approval_id=evidence["approval_id"],
                    l1_result_id=verified.get("L1"),
                    l2_result_id=verified.get("L2"),
                    l3_result_id=verified.get("L3"),
                    l3_preregistration_id=verified.get("L3"),
                    l3_confirmation_id=verified.get("L3")
                    if evidence["confirmed"]
                    else None,
                    replication_id=verified.get("L3")
                    if evidence["independently_replicated"]
                    else None,
                    reverification_id=evidence["evidence_id"]
                    if evidence["reverified"]
                    else None,
                )
                try:
                    validate_transition(source, target, approved)
                except ValueError:
                    error = "ERR_TRANSITION_EVIDENCE_INSUFFICIENT"

        detail.update(
            outcome="APPLIED" if error is None else "REJECTED", error_code=error
        )
        connection.execute(
            text("""INSERT INTO geo_core.audit_logs
                    (log_id, trace_id, actor_id, action_type, target_entity, detail_jsonb)
                    VALUES (:audit_id, :trace_id, :actor_id, 'STRATEGY_TRANSITION',
                            :target_entity, CAST(:detail AS jsonb))"""),
            {
                "audit_id": audit_id,
                "trace_id": request.trace_id,
                "actor_id": request.actor_id,
                "target_entity": request.strategy_id,
                "detail": json.dumps(detail),
            },
        )
        if error is None:
            connection.execute(
                text("""UPDATE geo_core.geo_strategies
                        SET lifecycle_status = CAST(:target AS geo_core.strategy_lifecycle_enum)
                        WHERE strategy_id = :strategy_id AND strategy_version = :strategy_version"""),
                {**strategy, "target": request.target_status},
            )

    return StrategyTransitionResult(audit_id, error is None, error)
