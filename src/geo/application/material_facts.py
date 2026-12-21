"""Governance for original materials and manually reviewed bitemporal facts."""

import json
from datetime import datetime
from typing import Annotated, Literal
from uuid import UUID, uuid4

from pydantic import AwareDatetime, Field, JsonValue, model_validator
from sqlalchemy import text
from sqlalchemy.engine import Connection

from geo.application.content_errors import ContentError, forbidden, invalid
from geo.application.content_models import Input, ShortText
from geo.infrastructure.db.repos.article_repo import get_version
from geo.infrastructure.db.repos.retention_repo import (
    ancestry,
    raw_record,
    read_verified,
)
from geo.infrastructure.storage.object_store import ObjectStore

Tier = Literal["A", "B", "C", "D"]
Zone = Literal["fact", "opinion", "marketing"]
Corpus = Literal["fact", "case", "external", "research"]


class MaterialInput(Input):
    project_id: UUID
    article_version_id: UUID
    zone_type: Zone
    corpus_zone: Corpus
    source_tier: Tier
    origin_ref: Annotated[str, Field(min_length=1, max_length=2000)]
    tier_basis: ShortText
    allow_production_use: bool = False
    allow_model_training: bool = False
    consent_expires_at: AwareDatetime | None = None

    @model_validator(mode="after")
    def enforce_zone(self) -> "MaterialInput":
        if self.zone_type == "fact" and self.source_tier == "D":
            raise ValueError("Tier D is forbidden in the fact zone.")
        if self.corpus_zone == "fact" and self.zone_type != "fact":
            raise ValueError("Only fact materials qualify for the fact corpus.")
        return self


class GradeInput(Input):
    source_tier: Tier
    tier_basis: ShortText


class RevokeInput(Input):
    reason: ShortText


class FactInput(Input):
    project_id: UUID
    material_id: UUID
    subject: ShortText
    attribute: ShortText
    value: JsonValue
    unit: ShortText | None = None
    evidence_start: Annotated[int, Field(ge=0)]
    evidence_text: Annotated[str, Field(min_length=1, max_length=4000)]
    valid_from: AwareDatetime
    valid_to: AwareDatetime | None = None
    fact_series_id: UUID | None = None
    corrects_claim_id: UUID | None = None

    @model_validator(mode="after")
    def validate_period(self) -> "FactInput":
        if self.value is None:
            raise ValueError("An atomic fact needs a value.")
        if self.valid_to is not None and self.valid_to <= self.valid_from:
            raise ValueError("Valid interval must be increasing.")
        if self.corrects_claim_id is not None and self.fact_series_id is None:
            raise ValueError("Correction requires its logical fact series.")
        return self


class QuickFactInput(FactInput):
    target_article_version_id: UUID
    missing_fact_field: ShortText
    action: Literal["REQUEST_MISSING_FACTS"] = "REQUEST_MISSING_FACTS"


def _audit(
    db: Connection,
    tenant: UUID,
    actor: str,
    action: str,
    identifier: UUID,
    detail: dict,
) -> None:
    db.execute(
        text("""
        INSERT INTO geo_core.audit_logs (trace_id,tenant_id,actor_id,action_type,target_entity,detail_jsonb)
        VALUES (:trace,:tenant,:actor,:action,:target,CAST(:detail AS jsonb))
    """),
        {
            "trace": uuid4(),
            "tenant": tenant,
            "actor": actor,
            "action": action,
            "target": str(identifier),
            "detail": json.dumps(detail),
        },
    )


def _material(db: Connection, identifier: UUID, *, lock: bool = False) -> dict:
    query = "SELECT * FROM geo_core.client_materials WHERE material_id=:id AND project_id IS NOT NULL"
    row = (
        db.execute(text(query + (" FOR UPDATE" if lock else "")), {"id": identifier})
        .mappings()
        .one_or_none()
    )
    if row is None:
        raise forbidden()
    return dict(row)


def _evidence(
    db: Connection, store: ObjectStore, version_id: UUID, *, human: bool
) -> tuple:
    version = get_version(db, version_id)
    chain = ancestry(db, version_id)
    if human and db.scalar(
        text("""
        SELECT EXISTS(SELECT 1 FROM geo_core.article_versions
        WHERE version_id=ANY(CAST(:chain AS uuid[])) AND origin_type='system_generated')
    """),
        {"chain": chain},
    ):
        raise invalid("Generated content and its derivatives cannot be fact sources.")
    record = raw_record(db, version_id)
    if record is None:
        raise ContentError(
            409, "ERR_P0_BACKFILL_REQUIRED", "Source requires raw-object backfill."
        )
    return version, record, read_verified(store, record).decode("utf-8")


def register_material(
    db: Connection, store: ObjectStore, actor: str, data: MaterialInput
) -> dict:
    version, record, _ = _evidence(
        db, store, data.article_version_id, human=data.zone_type == "fact"
    )
    if version.project_id != data.project_id:
        raise forbidden()
    values = data.model_dump() | {
        "tenant": record.tenant_id,
        "actor": actor,
        "uri": record.raw_object_uri,
        "digest": record.content_sha256,
    }
    identifier = db.scalar(
        text("""
        INSERT INTO geo_core.client_materials (
          tenant_id,project_id,article_version_id,zone_type,corpus_zone,source_tier,
          origin_ref,tier_basis,approved_by,approved_at,raw_object_uri,sha256_hash,
          allow_production_use,allow_model_training,consent_expires_at)
        VALUES (:tenant,:project_id,:article_version_id,:zone_type,:corpus_zone,:source_tier,
          :origin_ref,:tier_basis,:actor,clock_timestamp(),:uri,:digest,
          :allow_production_use,:allow_model_training,:consent_expires_at)
        ON CONFLICT (tenant_id,sha256_hash) DO NOTHING RETURNING material_id
    """),
        values,
    )
    if identifier is None:
        raise ContentError(
            409, "ERR_IDEMPOTENCY_CONFLICT", "The source hash is already registered."
        )
    _audit(
        db,
        record.tenant_id,
        actor,
        "MATERIAL_REGISTERED",
        identifier,
        {"zone": data.zone_type, "tier": data.source_tier, "basis": data.tier_basis},
    )
    return _material(db, identifier)


def grade_material(
    db: Connection, actor: str, identifier: UUID, data: GradeInput
) -> dict:
    current = _material(db, identifier, lock=True)
    if current["consent_revoked_at"] or (
        current["zone_type"] == "fact" and data.source_tier == "D"
    ):
        raise invalid("Source grade is ineligible.")
    if db.scalar(
        text(
            "SELECT EXISTS(SELECT 1 FROM geo_core.factual_claims WHERE source_material_id=:id)"
        ),
        {"id": identifier},
    ):
        raise ContentError(
            409, "ERR_GATE_BLOCKED", "Fact history binds the existing source grade."
        )
    db.execute(
        text(
            "UPDATE geo_core.client_materials SET source_tier=:source_tier,tier_basis=:tier_basis WHERE material_id=:id"
        ),
        data.model_dump() | {"id": identifier},
    )
    _audit(
        db,
        current["tenant_id"],
        actor,
        "MATERIAL_GRADED",
        identifier,
        {
            "before": current["source_tier"],
            "after": data.source_tier,
            "basis": data.tier_basis,
        },
    )
    return _material(db, identifier)


def revoke_material(
    db: Connection, actor: str, identifier: UUID, data: RevokeInput
) -> dict:
    current = _material(db, identifier, lock=True)
    if current["consent_revoked_at"] is None:
        db.execute(
            text("""
            UPDATE geo_core.client_materials SET consent_revoked_at=clock_timestamp(),revoke_reason=:reason,revoked_by=:actor
            WHERE material_id=:id
        """),
            {"id": identifier, "actor": actor, "reason": data.reason},
        )
        _audit(
            db,
            current["tenant_id"],
            actor,
            "MATERIAL_REVOKED",
            identifier,
            {"reason": data.reason},
        )
    return _material(db, identifier)


def _validate_fact_source(db: Connection, store: ObjectStore, data: FactInput) -> dict:
    source = _material(db, data.material_id, lock=True)
    if source["project_id"] != data.project_id:
        raise forbidden()
    if (
        source["zone_type"] != "fact"
        or source["corpus_zone"] != "fact"
        or source["source_tier"] == "D"
        or not db.scalar(
            text(
                "SELECT EXISTS(SELECT 1 FROM geo_core.active_materials WHERE material_id=:id)"
            ),
            {"id": data.material_id},
        )
    ):
        raise invalid("An approved, authorized fact source is required.")
    _, record, raw = _evidence(db, store, source["article_version_id"], human=True)
    end = data.evidence_start + len(data.evidence_text)
    if (
        raw[data.evidence_start : end] != data.evidence_text
        or record.content_sha256 != source["sha256_hash"]
    ):
        raise invalid("Evidence span does not match the retained original.")
    return source


def submit_fact(
    db: Connection, store: ObjectStore, tenant: UUID, actor: str, data: FactInput
) -> dict:
    _validate_fact_source(db, store, data)
    if isinstance(data, QuickFactInput):
        target = get_version(db, data.target_article_version_id)
        if target.project_id != data.project_id:
            raise forbidden()
    identifier = db.scalar(
        text("""
        INSERT INTO geo_core.fact_candidates(tenant_id,project_id,material_id,submitted_by,payload)
        VALUES (:tenant,:project,:material,:actor,CAST(:payload AS jsonb)) RETURNING candidate_id
    """),
        {
            "tenant": tenant,
            "project": data.project_id,
            "material": data.material_id,
            "actor": actor,
            "payload": data.model_dump_json(),
        },
    )
    return {"fact_id": identifier, "status": "PENDING_REVIEW"}


def confirm_fact(
    db: Connection, store: ObjectStore, actor: str, identifier: UUID
) -> dict:
    candidate = (
        db.execute(
            text(
                "SELECT * FROM geo_core.fact_candidates WHERE candidate_id=:id FOR UPDATE"
            ),
            {"id": identifier},
        )
        .mappings()
        .one_or_none()
    )
    if candidate is None:
        raise forbidden()
    if candidate["claim_id"] is not None:
        return {
            "fact_id": identifier,
            "claim_id": candidate["claim_id"],
            "status": "CONFIRMED",
        }
    payload = candidate["payload"]
    model = QuickFactInput if "target_article_version_id" in payload else FactInput
    data = model.model_validate(payload)
    source = _validate_fact_source(db, store, data)
    # The same project/subject/attribute has a stable immutable series identity.
    tenant = candidate["tenant_id"]
    from uuid import NAMESPACE_URL, uuid5

    series = uuid5(
        NAMESPACE_URL,
        json.dumps([str(tenant), str(data.project_id), data.subject, data.attribute]),
    )
    if data.fact_series_id is not None and data.fact_series_id != series:
        raise invalid("Fact series does not match subject, attribute and project.")
    db.execute(
        text("SELECT pg_advisory_xact_lock(hashtextextended(:key,0))"),
        {"key": f"geo.fact:{series}"},
    )
    stamp = db.scalar(text("SELECT clock_timestamp()"))
    params = {
        "tenant": tenant,
        "series": series,
        "stamp": stamp,
        "from": data.valid_from,
        "to": data.valid_to,
    }
    if data.corrects_claim_id is not None:
        closed = db.scalar(
            text("""
            UPDATE geo_core.factual_claims SET sys_period=tstzrange(lower(sys_period),:stamp,'[)'),claim_status='SUPERSEDED'
            WHERE tenant_id=:tenant AND fact_series_id=:series AND claim_id=:previous AND upper_inf(sys_period)
              AND valid_period=tstzrange(:from,:to,'[)') RETURNING claim_id
        """),
            params | {"previous": data.corrects_claim_id},
        )
        if closed is None:
            raise ContentError(
                409,
                "ERR_GATE_BLOCKED",
                "Correction requires the current exact valid segment.",
            )
    revision = db.scalar(
        text("""
        SELECT COALESCE(max(fact_revision),0)+1 FROM geo_core.factual_claims
        WHERE tenant_id=:tenant AND fact_series_id=:series
    """),
        params,
    )
    claim_id = uuid4()
    db.execute(
        text("""
        UPDATE geo_core.fact_candidates SET confirmed_by=:actor,confirmed_at=:stamp,claim_id=:claim WHERE candidate_id=:id
    """),
        {"actor": actor, "stamp": stamp, "claim": claim_id, "id": identifier},
    )
    db.execute(
        text("""
        INSERT INTO geo_core.factual_claims (
          tenant_id, project_id, source_material_id, source_tier, entity_key, claim_text,numeric_payload,
          valid_period,sys_period,fact_series_id,fact_revision,candidate_id,claim_id)
        VALUES (:tenant,:project,:source,:tier,:subject,:claim_text,CAST(:numeric_payload AS jsonb),
          tstzrange(:from,:to,'[)'),tstzrange(:stamp,NULL,'[)'),:series,:revision,:candidate,:claim)
    """),
        params
        | {
            "project": data.project_id,
            "source": data.material_id,
            "tier": source["source_tier"],
            "subject": data.subject,
            "claim_text": f"{data.subject} / {data.attribute}",
            "numeric_payload": json.dumps(
                {"attribute": data.attribute, "value": data.value, "unit": data.unit}
            ),
            "revision": revision,
            "candidate": identifier,
            "claim": claim_id,
        },
    )
    _audit(
        db,
        tenant,
        actor,
        "FACT_CONFIRMED",
        claim_id,
        {"candidate": str(identifier), "series": str(series), "revision": revision},
    )
    return {
        "fact_id": identifier,
        "claim_id": claim_id,
        "fact_series_id": series,
        "fact_revision": revision,
        "status": "CONFIRMED",
        "recorded_at": stamp,
    }


def query_facts(
    db: Connection, project: UUID, valid_at: datetime | None, system_at: datetime | None
) -> list[dict]:
    rows = db.execute(
        text("""
        SELECT f.claim_id,f.fact_series_id,f.fact_revision,f.source_material_id,f.source_tier,
            f.entity_key,f.numeric_payload,c.payload->>'evidence_text' AS evidence_text,
            (c.payload->>'evidence_start')::int AS evidence_start,c.confirmed_by,c.confirmed_at,
            m.article_version_id,m.raw_object_uri,lower(f.valid_period) AS valid_from,upper(f.valid_period) AS valid_to,
            lower(f.sys_period) AS system_from,upper(f.sys_period) AS system_to
        FROM geo_core.factual_claims f JOIN geo_core.fact_candidates c ON f.candidate_id=c.candidate_id
        JOIN geo_core.active_materials m ON m.material_id=f.source_material_id AND m.tenant_id=f.tenant_id
        WHERE f.project_id=:project AND f.claim_status IN ('ACTIVE','SUPERSEDED') AND m.corpus_zone='fact'
          AND f.valid_period @> COALESCE(CAST(:valid_at AS timestamptz),statement_timestamp())
          AND f.sys_period @> COALESCE(CAST(:system_at AS timestamptz),statement_timestamp())
          AND NOT EXISTS (SELECT 1 FROM geo_core.restricted_material_versions rv WHERE rv.version_id=m.article_version_id)
        ORDER BY f.entity_key,f.fact_series_id
    """),
        {"project": project, "valid_at": valid_at, "system_at": system_at},
    ).mappings()
    return [dict(row) for row in rows]
