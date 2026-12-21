"""Catalog import and read access. Approval remains with the WP03 service."""

import json
from datetime import datetime
from uuid import UUID

from sqlalchemy import text
from sqlalchemy.engine import Connection

from geo.strategies.lifecycle import StrategyPolicy
from geo.strategies.loader import (
    BASELINE_IDS,
    LEGACY_IDS,
    SeedBundle,
    canonical_strategy_id,
)
from geo.strategies.relations import Relation, StrategyGraph

REVISION = "wp09-seeds-v1"


def _json(value: object) -> str:
    return json.dumps(value, ensure_ascii=False, sort_keys=True, allow_nan=False)


def _assert_record(actual, expected, identifier: str) -> None:
    if actual != expected:
        raise ValueError(
            f"Version already registered with different data: {identifier}"
        )


def register_seed(db: Connection, bundle: SeedBundle) -> None:
    """Called by maintenance in a transaction. No approval or status updates."""
    db.execute(text("LOCK TABLE geo_core.geo_strategies IN SHARE ROW EXCLUSIVE MODE"))
    collisions = (
        db.execute(
            text("""
        SELECT strategy_id FROM geo_core.geo_strategies WHERE strategy_id=ANY(:ids)
    """),
            {"ids": list(LEGACY_IDS)},
        )
        .scalars()
        .all()
    )
    if collisions:
        raise ValueError(
            f"Legacy IDs require reviewed reference migration: {', '.join(collisions)}"
        )
    for key in BASELINE_IDS:
        card = bundle.cards[key]
        d, meta = card["definition"], card["metadata"]
        args = {
            "id": key,
            "version": d["version"],
            "name": d["name"],
            "revision": REVISION,
            "payload": _json(d),
            "metadata": _json(meta),
            "attrs": _json(d["model_attributes"]),
        }
        db.execute(
            text("""
            INSERT INTO geo_core.geo_strategies (
                strategy_id,strategy_version,strategy_name,dsl_payload,static_attrs_16,catalog_revision,catalog_metadata)
            VALUES (:id,:version,:name,CAST(:payload AS jsonb),CAST(:attrs AS jsonb),:revision,CAST(:metadata AS jsonb))
            ON CONFLICT (strategy_id,strategy_version) DO NOTHING
        """),
            args,
        )
        current = db.execute(
            text("""
            SELECT strategy_name,dsl_payload,static_attrs_16,catalog_revision,catalog_metadata
            FROM geo_core.geo_strategies WHERE strategy_id=:id AND strategy_version=:version
        """),
            args,
        ).one()
        _assert_record(
            tuple(current), (d["name"], d, d["model_attributes"], REVISION, meta), key
        )
        record = card["research_evidence"]
        db.execute(
            text("""
            INSERT INTO geo_core.strategy_research_evidence(strategy_id,strategy_version,source_id,research_record)
            VALUES (:id,:version,:revision,CAST(:research AS jsonb)) ON CONFLICT DO NOTHING
        """),
            args | {"research": _json(record)},
        )
        found = db.scalar(
            text("""
            SELECT research_record FROM geo_core.strategy_research_evidence
            WHERE strategy_id=:id AND strategy_version=:version AND source_id=:revision
        """),
            args,
        )
        _assert_record(found, record, key)
    for item in bundle.operations.values():
        operation = item.model_dump(mode="json")
        params = {
            "id": item.operation_id,
            "op_version": item.operation_version,
            "parent": item.parent_strategy_id,
            "data": _json(operation),
            "strategy_version": bundle.cards[item.parent_strategy_id]["definition"][
                "version"
            ],
        }
        db.execute(
            text("""
            INSERT INTO geo_core.strategy_operations(operation_id,operation_version,parent_strategy_id,
                parent_strategy_version,definition)
            VALUES (:id,:op_version,:parent,:strategy_version,CAST(:data AS jsonb)) ON CONFLICT DO NOTHING
        """),
            params,
        )
        stored = db.scalar(
            text("""
            SELECT definition FROM geo_core.strategy_operations WHERE operation_id=:id AND operation_version=:op_version
                AND parent_strategy_version=:strategy_version
        """),
            params,
        )
        _assert_record(stored, operation, item.operation_id)
    for edge in bundle.graph.edges:
        params = {
            "revision": REVISION,
            "src": edge.source,
            "dst": edge.target,
            "src_ver": bundle.cards[edge.source]["definition"]["version"],
            "dst_ver": bundle.cards[edge.target]["definition"]["version"],
            "kind": "SYNERGIZES_WITH" if edge.kind == "SYNERGY" else edge.kind,
            "condition": _json(edge.condition) if edge.condition is not None else None,
        }
        db.execute(
            text("""
            INSERT INTO geo_core.strategy_graph_edges(src_strategy_id,dst_strategy_id,edge_type,
              evidence_source,src_version,dst_version,catalog_revision,relation_condition)
            VALUES (:src,:dst,:kind,'phase10 appendix G; research',:src_ver,:dst_ver,:revision,CAST(:condition AS jsonb))
            ON CONFLICT DO NOTHING
        """),
            params,
        )
        stored = db.execute(
            text("""
            SELECT relation_condition,interaction_weight FROM geo_core.strategy_graph_edges WHERE catalog_revision=:revision
              AND src_strategy_id=:src AND dst_strategy_id=:dst AND src_version=:src_ver AND dst_version=:dst_ver
              AND edge_type=:kind
        """),
            params,
        ).one()
        _assert_record(
            tuple(stored),
            (edge.condition, 0),
            f"{edge.source}:{edge.target}:{edge.kind}",
        )


def catalog(
    db: Connection, identifier: str | None = None, *, as_of: datetime | None = None
) -> list[dict]:
    key = canonical_strategy_id(identifier) if identifier is not None else None
    return [
        dict(row)
        for row in db.execute(
            text("""
        SELECT s.strategy_id,s.strategy_version,s.strategy_name,s.dsl_payload AS definition,
            s.catalog_metadata AS metadata, r.research_record AS research_evidence,
            CASE WHEN CAST(:as_of AS timestamptz) IS NULL THEN s.lifecycle_status::text
              ELSE COALESCE(h.lifecycle_status,'S2_CANDIDATE_DSL') END AS lifecycle_status
        FROM geo_core.geo_strategies s
        JOIN geo_core.strategy_research_evidence r USING (strategy_id,strategy_version)
        LEFT JOIN LATERAL (
          SELECT lifecycle_status FROM geo_core.strategy_lifecycle_history
          WHERE strategy_id=s.strategy_id AND strategy_version=s.strategy_version AND created_at<=:as_of
          ORDER BY created_at DESC,log_id DESC LIMIT 1
        ) h ON TRUE
        WHERE s.catalog_revision=:revision AND r.source_id=:revision
          AND (CAST(:id AS text) IS NULL OR s.strategy_id=:id)
          AND (CAST(:as_of AS timestamptz) IS NULL OR s.created_at<=:as_of)
        ORDER BY s.strategy_id,s.version_num DESC
    """),
            {"revision": REVISION, "id": key, "as_of": as_of},
        ).mappings()
    ]


def read_graph(db: Connection) -> StrategyGraph:
    rows = catalog(db)
    versions = {r["strategy_id"]: r["strategy_version"] for r in rows}
    edges = []
    for row in db.execute(
        text("""
        SELECT src_strategy_id,dst_strategy_id,src_version,dst_version,edge_type,relation_condition
        FROM geo_core.strategy_graph_edges WHERE catalog_revision=:revision
    """),
        {"revision": REVISION},
    ).mappings():
        src, dst, kind = (
            row["src_strategy_id"],
            row["dst_strategy_id"],
            row["edge_type"],
        )
        if (versions.get(src), versions.get(dst)) != (
            row["src_version"],
            row["dst_version"],
        ):
            raise ValueError("Catalog graph crosses strategy versions.")
        edges.append(
            Relation(
                source=src,
                target=dst,
                kind="SYNERGY" if kind == "SYNERGIZES_WITH" else kind,
                condition=row["relation_condition"],
            )
        )
    ranks = {
        r["strategy_id"]: r["definition"]["graph_relations"]["precedence_rank"]
        for r in rows
    }
    return StrategyGraph(ranks, tuple(edges))


def operations_for(db: Connection, identifier: str, version: str) -> list[dict]:
    return list(
        db.execute(
            text("""
        SELECT definition FROM geo_core.strategy_operations
        WHERE parent_strategy_id=:id AND parent_strategy_version=:version ORDER BY operation_id,operation_version
    """),
            {"id": canonical_strategy_id(identifier), "version": version},
        ).scalars()
    )


def project_approvals(
    db: Connection, platform: str, decided_at: datetime
) -> set[tuple]:
    return {
        tuple(row)
        for row in db.execute(
            text("""
            SELECT strategy_id,strategy_version,approval_id,experiment_id
            FROM geo_core.strategy_project_approvals
            WHERE platform_id=:platform AND available_at<=:at
        """),
            {"platform": platform, "at": decided_at},
        )
    }


def read_policy(
    db: Connection,
    tenant_id: UUID,
    identifier: str,
    version: str,
    platform: str,
    decided_at: datetime,
) -> StrategyPolicy | None:
    row = (
        db.execute(
            text("""
        SELECT policy_version AS version,valid_from,valid_until,source_reference,last_verified_at,
           next_review_at,evidence_window_seconds,model_version_scope,review_required,suspension_reason
        FROM geo_core.strategy_use_policies WHERE tenant_id=:tenant AND strategy_id=:id
          AND strategy_version=:version AND platform_id=:platform AND recorded_at<=:at
        ORDER BY policy_version DESC LIMIT 1
    """),
            {
                "tenant": tenant_id,
                "id": canonical_strategy_id(identifier),
                "version": version,
                "platform": platform,
                "at": decided_at,
            },
        )
        .mappings()
        .one_or_none()
    )
    if row is None:
        return None
    return StrategyPolicy(
        **(dict(row) | {"model_version_scope": tuple(row["model_version_scope"])})
    )
