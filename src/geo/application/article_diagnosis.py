"""Version-scoped article diagnosis using retained evidence and a server-owned decision time."""

import json
from dataclasses import asdict, replace
from datetime import UTC, datetime
from time import perf_counter
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import AwareDatetime, Field, RootModel, model_validator
from sqlalchemy import text
from sqlalchemy.engine import Connection

from geo.application.content_errors import ContentError, forbidden, invalid
from geo.application.content_models import Input, ShortText
from geo.application.material_facts import query_facts
from geo.document_processing.ax_audit import AXObservation, audit_ax
from geo.document_processing.frozen_blocks import freeze_blocks
from geo.document_processing.ir import DocumentIR, parse_document
from geo.features.extractors import CLAIM, Context, extract_features
from geo.features.manifest import manifest
from geo.features.pit import visible_at
from geo.features.scope import Computation, FeatureScope
from geo.infrastructure.db.repos.feature_pit import write_scoped_feature
from geo.infrastructure.db.repos.retention_repo import (
    ancestry,
    raw_record,
    read_verified,
)
from geo.infrastructure.db.repos.workflow_source import workflow_version
from geo.infrastructure.storage.object_store import ObjectStore, StorageError


class LockInput(Input):
    # Index links to the deterministic parser order; SHA-256 prevents locking a different block.
    block_index: Annotated[int, Field(ge=0)]
    original_sha256: Annotated[str, Field(pattern=r"^[0-9a-f]{64}$")]
    reason: ShortText


class DiagnosisConfig(Input):
    parser_version: Literal["wp08-ir-1", "wp08-ir-2", "wp08-ir-3"] = "wp08-ir-2"
    freezes: tuple[LockInput, ...] = Field(default=(), max_length=100)


class DiagnosisRequest(Input):
    article_version_id: UUID
    project_id: UUID
    target_platform: ShortText | None = None
    query_id: UUID | None = None
    decided_at: AwareDatetime | None = None
    feature_manifest_version: Literal["feature_manifest_v1"] = "feature_manifest_v1"
    diagnosis_config: DiagnosisConfig = DiagnosisConfig()

    @model_validator(mode="after")
    def explicit_version(self) -> "DiagnosisRequest":
        indices = [item.block_index for item in self.diagnosis_config.freezes]
        if len(indices) != len(set(indices)):
            raise ValueError("A block can only be locked once.")
        return self


def source_version(db: Connection, article_id: UUID, payload: DiagnosisRequest):
    version = workflow_version(db, payload.article_version_id)
    if (
        version.project_id != payload.project_id
        or version.source_article_id != article_id
    ):
        raise forbidden()
    return version


def _observation(
    db: Connection, version_id: UUID, decided_at: datetime, store: ObjectStore
) -> AXObservation:
    from geo.document_processing.retention import P0Record, PageSnapshot

    rows = db.execute(
        text("""
        SELECT * FROM geo_core.retained_article_objects WHERE article_version_id=:id
          AND object_kind='snapshot' AND created_at<=:at ORDER BY created_at DESC,object_name LIMIT 20
    """),
        {"id": version_id, "at": decided_at},
    ).mappings()
    for row in rows:
        record = P0Record.model_validate(dict(row))
        try:
            page = PageSnapshot.model_validate_json(read_verified(store, record))
        except (ValueError, StorageError):
            continue
        if visible_at(page.captured_at, decided_at):
            return AXObservation(
                dom_snapshot=page.dom_snapshot, ax_snapshot=page.ax_snapshot
            )
    return AXObservation()


def facts_at(db: Connection, project: UUID, decided_at: datetime) -> tuple[dict, ...]:
    facts = []
    for row in query_facts(db, project, decided_at, decided_at):
        if row["confirmed_at"] is None or not visible_at(
            row["confirmed_at"], decided_at
        ):
            continue
        origin = db.execute(
            text("""
            SELECT origin_ref FROM geo_core.active_materials
            WHERE material_id=:id AND created_at<=:at AND approved_at<=:at
        """),
            {"id": row["source_material_id"], "at": decided_at},
        ).one_or_none()
        if origin:
            facts.append(row | {"origin_ref": origin[0]})
    return tuple(facts)


def _entities(
    db: Connection, project_id: UUID, decided_at: datetime
) -> tuple[tuple[str, ...], ...]:
    # Mutable project associations have no historical journal. Do not reconstruct earlier bindings.
    row = db.execute(
        text("""
        SELECT b.brand_name,b.aliases,p.product_name
        FROM geo_core.content_portfolios c
        LEFT JOIN geo_core.brands b ON b.brand_id=c.brand_id AND b.tenant_id=c.tenant_id AND b.created_at<=:at
        LEFT JOIN geo_core.products_services p ON p.product_id=c.product_id AND p.tenant_id=c.tenant_id AND p.created_at<=:at
        WHERE c.portfolio_id=:id AND COALESCE(c.updated_at,c.created_at)<=:at
    """),
        {"id": project_id, "at": decided_at},
    ).one_or_none()
    if row is None:
        return ()
    result = []
    if row.brand_name:
        result.append((row.brand_name, *(row.aliases or ())))
    if row.product_name:
        result.append((row.product_name,))
    return tuple(result)


def diagnose(
    db: Connection,
    store: ObjectStore,
    article_id: UUID,
    payload: DiagnosisRequest,
    *,
    decided_at: datetime,
    query_terms: tuple[str, ...] = (),
) -> dict:
    started = perf_counter()
    version = source_version(db, article_id, payload)
    record = raw_record(db, payload.article_version_id)
    if record is None:
        raise ContentError(
            409,
            "ERR_P0_BACKFILL_REQUIRED",
            "Diagnosis requires retained original bytes.",
        )
    if not visible_at(version.updated_at, decided_at) or not visible_at(
        record.created_at, decided_at
    ):
        raise ContentError(
            409,
            "ERR_PIT_VIOLATION",
            "The source version was unavailable at the decision time.",
        )
    raw = read_verified(store, record)
    ancestry(db, payload.article_version_id)
    ir = parse_document(
        raw,
        record.input_format,
        version_id=payload.article_version_id,
        tenant_id=version.tenant_id,
        source_uri=record.raw_object_uri,
        parser_version=payload.diagnosis_config.parser_version,
    )
    targets = {}
    for lock in payload.diagnosis_config.freezes:
        if (
            lock.block_index >= len(ir.blocks)
            or ir.blocks[lock.block_index].content_sha256 != lock.original_sha256
        ):
            raise invalid("The requested freeze does not match the original block.")
        targets[ir.blocks[lock.block_index].block_id] = lock.reason
    mask = freeze_blocks(ir, targets, decided_at)
    ir = _mark_candidates(ir, targets)
    ax = audit_ax(ir, _observation(db, payload.article_version_id, decided_at, store))
    facts = facts_at(db, payload.project_id, decided_at)
    from geo.document_processing.knowledge_chunking import ChunkPolicy, slice_document

    body = "\n".join(
        b.normalized_text
        for b in ir.blocks
        if b.block_type in {"PARAGRAPH", "LIST_ITEM", "TABLE_ROW"}
    )
    spans = tuple(
        chunk.chunk_text
        for chunk in slice_document(body, ChunkPolicy(), markdown=False)
    )
    context = Context(
        ir,
        ax,
        facts,
        facts_available=bool(facts),
        entities=_entities(db, payload.project_id, decided_at),
        body_chunks=spans,
        query_terms=query_terms,
    )
    feature_values = extract_features(context)
    for identifier, entry in feature_values.items():
        if identifier in {"F_ART_01", "F_QRY_01", "F_QRY_02", "F_EV_DIR"}:
            entry["computation"] = None
            continue
        entry["computation"] = Computation(
            method="heuristic"
            if identifier.startswith("F_ART_")
            else "deterministic_rule",
            device="cpu",
            validation="contract_verified",
        ).model_dump(mode="json")
    evidence = [
        ref
        for key in ("F_ART_07", "F_ART_16")
        for ref in feature_values[key]["references"]
        if isinstance(ref, dict) and "claim_id" in ref
    ]
    from geo.document_processing.source_understanding import understand

    return {
        **(
            {"source_understanding": understand(raw, ir)}
            if ir.parser_version == "wp08-ir-3"
            else {}
        ),
        "diagnosis_id": uuid4(),
        "trace_id": uuid4(),
        "article_version_id": payload.article_version_id,
        "root_family_id": version.root_family_id,
        "manifest_version": manifest()["manifest_version"],
        "manifest_sha256": manifest()["content_sha256"],
        "decided_at": decided_at,
        "document_structure": asdict(ir),
        "frozen_blocks": [asdict(item) for item in mask],
        "ax_audit": ax,
        "feature_values": feature_values,
        "availability_mask": {
            key: item["status"] == "AVAILABLE" for key, item in feature_values.items()
        },
        "missing_features": [
            key for key, item in feature_values.items() if item["status"] != "AVAILABLE"
        ],
        "unavailable_features": [
            key
            for key, item in feature_values.items()
            if item["status"] in {"MODEL_UNAVAILABLE", "ERROR"}
        ],
        "evidence_references": evidence,
        "diagnostics": {
            "warnings": ir.warnings,
            "query_id": payload.query_id,
            "target_platform": payload.target_platform,
            "elapsed_ms": round((perf_counter() - started) * 1000, 3),
        },
    }


def _mark_candidates(ir: DocumentIR, targets: dict[UUID, str]) -> DocumentIR:
    return replace(
        ir,
        blocks=tuple(
            replace(block, frozen_status="HARD_FROZEN")
            if block.block_id in targets
            else replace(block, frozen_status="CANDIDATE_PROTECTION")
            if block.position_status == "EXACT" and CLAIM.search(block.normalized_text)
            else block
            for block in ir.blocks
        ),
    )


def write_snapshot(
    db: Connection,
    tenant: UUID,
    article_id: UUID,
    payload: DiagnosisRequest,
    report: dict,
    *,
    failed: bool = False,
) -> None:
    document = RootModel(report).model_dump(mode="json")
    document["request"] = payload.model_dump(mode="json")
    values = report.get("feature_values", {})
    db.execute(
        text("""
        INSERT INTO geo_core.article_diagnoses(diagnosis_id,tenant_id,source_article_id,article_version_id,
            decided_at,manifest_version,manifest_sha256,snapshot_jsonb,trace_id,diagnosis_status,ax_score,fragmentation_score)
        VALUES (:diagnosis,:tenant,:article,:version,:at,:manifest,:digest,CAST(:snapshot AS jsonb),
            :trace,:status,:ax,:fragmentation)
    """),
        {
            "diagnosis": report["diagnosis_id"],
            "tenant": tenant,
            "article": article_id,
            "version": payload.article_version_id,
            "at": report["decided_at"],
            "manifest": manifest()["manifest_version"],
            "digest": manifest()["content_sha256"],
            "snapshot": json.dumps(document),
            "trace": report["trace_id"],
            "status": "failed" if failed else "completed",
            "ax": values.get("F_AX_01", {}).get("value"),
            "fragmentation": values.get("F_ART_09", {}).get("value"),
        },
    )
    if failed:
        return
    registry = db.execute(
        text("""
        SELECT feature_id,feature_group,direction_sign FROM geo_core.feature_registry
        WHERE manifest_version=:version AND manifest_sha256=:digest
    """),
        {
            "version": manifest()["manifest_version"],
            "digest": manifest()["content_sha256"],
        },
    ).all()
    definitions = {
        (row["feature_id"], row["feature_group"], row["direction"])
        for row in manifest()["features"]
    }
    if set(registry) != definitions:
        raise ContentError(
            503,
            "ERR_FEATURE_REGISTRY_MISMATCH",
            "The deployed feature registry differs from its manifest.",
        )
    scope = FeatureScope(kind="ARTICLE_VERSION", project_id=payload.project_id)
    legacy_values = {}
    for identifier, entry in values.items():
        if identifier.startswith("F_QRY_") or identifier == "F_EV_DIR":
            # A public diagnosis has no trusted query version or strategy context.
            legacy_values[identifier] = entry
            continue
        computation = Computation.model_validate(
            entry["computation"]
            or {
                "method": "deterministic_rule",
                "device": "cpu",
                "validation": "contract_verified",
            }
        )
        write_scoped_feature(
            db,
            report["diagnosis_id"],
            identifier,
            entry,
            scope,
            computation,
            available_at=report["decided_at"],
        )
    db.execute(
        text("""
        INSERT INTO geo_core.feature_values(feature_id,source_article_id,root_family_id,feature_version,numeric_value,
            as_of_ts,tenant_id,diagnosis_id,value_jsonb,availability)
        VALUES (:id,:article,:family,:feature_version,:numeric,:at,:tenant,:diagnosis,CAST(:value AS jsonb),:availability)
    """),
        [
            {
                "id": identifier,
                "article": article_id,
                "family": report["root_family_id"],
                "feature_version": f"{entry['extractor_version']}:{report['diagnosis_id']}",
                "numeric": entry["value"]
                if isinstance(entry["value"], int | float)
                else None,
                "at": report["decided_at"],
                "tenant": tenant,
                "diagnosis": report["diagnosis_id"],
                "value": json.dumps(entry),
                "availability": entry["status"],
            }
            for identifier, entry in legacy_values.items()
        ],
    )


def decision_now(db: Connection) -> datetime:
    return db.scalar(text("SELECT clock_timestamp()")).astimezone(UTC)
