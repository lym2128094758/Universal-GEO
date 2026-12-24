"""Run a reviewed WP11 plan in the isolated local generation boundary."""

from datetime import timedelta
from hashlib import sha256
from uuid import UUID, uuid4, uuid5

from sqlalchemy import text
from sqlalchemy.exc import SQLAlchemyError

from geo.application.content_errors import ContentError, forbidden
from geo.application.plan_review import current_source, load_archive
from geo.generation import open_slots
from geo.generation.executor import execute
from geo.generation.labeling import metadata
from geo.generation.patch_engine import PatchBook, fail, parse_source
from geo.generation.programs import brand_binding
from geo.generation.prompts import PilotBrief
from geo.infrastructure.db.repos import generation_repo, plan_repo
from geo.infrastructure.db.repos.retention_repo import raw_record, read_verified
from geo.infrastructure.db.repos.workflow_source import workflow_root, workflow_version
from geo.infrastructure.llm.authorization import external_receipt_authorized
from geo.infrastructure.storage.object_store import ObjectKey, StorageError

APPROVAL_TTL = timedelta(hours=24)


def approved_source(db, store, tenant, report, request):
    source, now = current_source(db, store, tenant, report, review=True)
    row = plan_repo.latest(db, UUID(report["decision_id"]))
    if (
        row is None
        or row["plan_id"] != request.plan_id
        or row["plan_sha256"] != request.expected_plan_hash
    ):
        raise fail(
            "ERR_GENERATION_PLAN_STALE",
            "Plan must match the current approved revision.",
        )
    review = next(
        (
            r
            for r in plan_repo.reviews(db, UUID(report["decision_id"]))
            if r["plan_id"] == row["plan_id"]
        ),
        None,
    )
    if (
        review is None
        or review["action"] != "APPROVE"
        or not timedelta(0) <= now - review["reviewed_at"] <= APPROVAL_TTL
    ):
        raise fail(
            "ERR_GENERATION_APPROVAL_REQUIRED",
            "A current, unexpired approval is required.",
        )
    return load_archive(row, source), review


def _evidence(db, store, archive: dict) -> dict[str, str]:
    evidence = {}
    for identifier, ref in archive["fact_refs"].items():
        record = raw_record(db, UUID(ref["source_article_version_id"]))
        if record is None:
            raise fail(
                "ERR_GENERATION_FACT_UNAVAILABLE", "An evidence object is unavailable."
            )
        # Read only the approved evidence span from the trusted WP06 claim row.
        row = db.execute(
            text("""
            SELECT c.payload->>'evidence_text', (c.payload->>'evidence_start')::int
            FROM geo_core.fact_candidates c JOIN geo_core.factual_claims f USING (candidate_id)
            WHERE f.claim_id=:id AND f.project_id=:project AND f.claim_status='ACTIVE'
        """),
            {"id": UUID(identifier), "project": UUID(archive["scope"]["project_id"])},
        ).one_or_none()
        source = read_verified(store, record).decode()
        if not row or source[row[1] : row[1] + len(row[0])] != row[0]:
            raise fail(
                "ERR_GENERATION_FACT_UNAVAILABLE", "Evidence span is unavailable."
            )
        evidence[identifier] = row[0]
    return evidence


def generate(
    db,
    store,
    tenant,
    report,
    request,
    key: str,
    actor: str,
    provider_factory=None,
    *,
    external=None,
    pilot: PilotBrief | None = None,
) -> dict:
    if report["mode"] != "OFFLINE_SIMULATION":
        raise forbidden()
    if pilot is not None and (
        external is None
        or request.external_material_id is None
        or sha256(pilot.query.encode()).hexdigest()
        != report.get("semantic_query_sha256")
    ):
        raise forbidden()
    # The request can be associated only with a plan in the active tenant/project.
    binding = plan_repo.revision(db, UUID(report["decision_id"]), request.plan_id)
    if binding is None:
        raise forbidden()
    archive, review = approved_source(db, store, tenant, report, request)
    previous = generation_repo.find_attempt(
        db, UUID(report["decision_id"]), request.plan_id, key
    )
    if previous:
        if (
            previous["receipt"].get("external_material_id")
            != (
                str(request.external_material_id)
                if request.external_material_id
                else None
            )
            or previous["plan_id"] != request.plan_id
            or previous["plan_hash"] != request.expected_plan_hash
        ):
            raise fail(
                "ERR_IDEMPOTENCY_CONFLICT", "Request key is bound to another plan."
            )
        if previous["receipt"][
            "status"
        ] == "SUCCEEDED" and not external_receipt_authorized(
            db, tenant, previous["receipt"]
        ):
            raise forbidden()
        return previous["receipt"]

    run_id = uuid4()
    article = workflow_version(db, UUID(report["article_version_id"]))
    candidate = uuid5(run_id, "candidate")
    result = {
        "run_id": str(run_id),
        "decision_id": report["decision_id"],
        "trace_id": report["trace_id"],
        "project_id": report["project_id"],
        "plan_id": str(request.plan_id),
        "plan_hash": request.expected_plan_hash,
        "plan_revision": archive["plan_revision"],
        "article_version_id": report["article_version_id"],
        "root_family_id": report["root_family_id"],
        "candidate_version_id": None,
        "plan_valid": True,
        "review_approved": True,
        "review_id": str(review["review_id"]),
        "execution_eligible": False,
        "isolated_execution_eligible": True,
        "publication_eligible": False,
        "training_eligible": False,
    }
    if request.external_material_id:
        result["external_material_id"] = str(request.external_material_id)
    candidate_key = ObjectKey(tenant, article.root_family_id, f"{candidate}-raw")
    wrote = False
    try:
        with db.begin_nested():
            original = raw_record(db, article.version_id)
            if original is None:
                raise fail(
                    "ERR_GENERATION_SOURCE_STALE", "Retained source is unavailable."
                )
            raw = read_verified(store, original)
            ir = parse_source(raw, original, archive)
            book = PatchBook(raw, ir, archive, run_id)
            brand_alias = (
                brand_binding(db, report, raw.decode())
                if any(slot["operation_id"] == "OP_09A" for slot in archive["slots"])
                else None
            )
            if external is not None and not db.scalar(
                text("""
                SELECT EXISTS (
                    SELECT 1 FROM geo_core.active_materials
                    WHERE tenant_id=:tenant AND project_id=:project AND material_id=:material
                    AND article_version_id=:version AND corpus_zone<>'research'
                )
            """),
                {
                    "tenant": tenant,
                    "project": request.project_id,
                    "material": request.external_material_id,
                    "version": (
                        workflow_root(db, article.version_id) or article.version_id
                        if archive.get("operation_profile") == open_slots.PROFILE
                        else article.version_id
                    ),
                },
            ):
                raise forbidden()
            output, receipt = execute(
                book,
                _evidence(db, store, archive),
                provider_factory,
                brand_alias=brand_alias,
                gateway_engine=db.engine,
                external=external,
                external_material_id=request.external_material_id,
                pilot=pilot,
            )
            result |= receipt | {
                "status": "TECHNICAL_TICKET"
                if "work_order" in receipt
                else ("NO_OP" if output == raw else "SUCCEEDED"),
                "labeling": metadata(receipt["is_mock"], external=external is not None),
            }
            if result["status"] == "SUCCEEDED":
                # Recheck policy and approval after potentially long generation,
                # before persisting candidate bytes or issuing a successful receipt.
                approved_source(db, store, tenant, report, request)
                if not external_receipt_authorized(db, tenant, result):
                    raise forbidden()
                generation_repo.store_candidate(
                    db,
                    store,
                    article,
                    candidate,
                    output,
                    original.input_format,
                    run_id,
                    request.plan_id,
                )
                wrote = True
                result["candidate_version_id"] = str(candidate)
            generation_repo.save_attempt(db, report, result, key, actor)
    except (ContentError, StorageError, SQLAlchemyError) as exc:
        if wrote and store.exists(candidate_key):
            store.delete(candidate_key)
        result = {
            k: result[k]
            for k in (
                "run_id",
                "decision_id",
                "trace_id",
                "project_id",
                "plan_id",
                "plan_hash",
                "plan_revision",
                "article_version_id",
            )
        } | {
            **(
                {"external_material_id": str(request.external_material_id)}
                if request.external_material_id
                else {}
            ),
            "status": "FAILED",
            "candidate_version_id": None,
            "publication_eligible": False,
            "training_eligible": False,
            "execution_eligible": False,
            "isolated_execution_eligible": False,
            "failure_reason": (
                exc.code
                if isinstance(exc, ContentError)
                else "ERR_GENERATION_PERSISTENCE"
            ),
        }
        generation_repo.save_attempt(db, report, result, key, actor)
    return result
