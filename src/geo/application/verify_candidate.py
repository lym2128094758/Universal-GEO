"""Independently verify a retained candidate and persist terminal dispositions."""

import json
import re
from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import text

from geo.application.content_errors import ContentError, forbidden
from geo.application.generate_article import _evidence
from geo.application.plan_review import current_source, load_archive
from geo.decision.plan_models import digest
from geo.document_processing.audience_layout import OPERATION
from geo.generation import exec001_source, open_slots
from geo.generation.patch_engine import parse_source
from geo.generation.semantic_templates import BOUNDARY_LABEL
from geo.generation.semantic_templates import POLICY as SEMANTIC_POLICY
from geo.infrastructure.db.repos import generation_repo, plan_repo
from geo.infrastructure.db.repos.retention_repo import raw_record, read_verified
from geo.infrastructure.llm.authorization import external_receipt_authorized
from geo.infrastructure.storage.object_store import StorageError
from geo.verification import cascade_scan, rerank_cliff, vcr_check
from geo.verification.document_integrity import verify_document
from geo.verification.evidence_alignment import compare_evidence
from geo.verification.exec001_semantic_audit import numeric_findings, summary_findings
from geo.verification.fact_gate import Finding, compare
from geo.verification.independent_shadow import Evidence
from geo.verification.independent_shadow import audit as independent_audit
from geo.verification.sentence_move import prove as sentence_move_proof
from geo.verification.verification_policy import disposition, group
from geo.verification.verification_result import result


def scope(db, tenant: UUID, project: UUID, version: UUID, *, writing: bool):
    db.execute(
        text("SELECT set_config('geo.wp11_project_id',:project,true)"),
        {"project": str(project)},
    )
    receipt = generation_repo.candidate_receipt(db, version)
    if receipt is None or receipt["project_id"] != str(project):
        raise forbidden()
    report = plan_repo.scope(
        db,
        tenant=tenant,
        project=project,
        run=UUID(receipt["decision_id"]),
        writing=writing,
    )
    return report, receipt


def history(db, version: UUID) -> list[dict]:
    return list(
        db.scalars(
            text("""
        SELECT audit_detail_jsonb FROM geo_core.verification_audits
        WHERE wp13_candidate_id=:candidate ORDER BY audited_at,audit_id
    """),
            {"candidate": version},
        )
    )


def open_evidence_diagnostics(audit, authorized):
    """Explain holds. Scope-preserving reorder hints never confer authorization."""
    reasons = []
    hints = []
    for field, code in (
        ("duplicate_leads", "DUPLICATE_LEAD"),
        ("missing_occurrences", "CLAIM_REMOVED"),
        ("unbound_heading_review", "HEADING_UNBOUND"),
        ("protected_markup_changed", "PROTECTED_MARKUP"),
        ("unsupported_quantities", "QUANTITY_NOT_SUPPORTED"),
        ("qualifiers_unresolved", "CONDITION_LOST"),
        ("explicit_numeric_conflict", "NUMERIC_CONFLICT"),
    ):
        if audit.get(field):
            reasons.append(code)
    for index, addition in enumerate(audit.get("unsupported_candidate_claims", ())):
        matches = []
        for identifier, claim in authorized.items():
            # Example: 甲仅在乙受理补办 -> 甲的补办仅在乙受理.
            parsed = re.fullmatch(
                r"([一-鿿A-Za-z0-9]{2,48})仅在([一-鿿A-Za-z0-9]{2,48})受理(补办|登记|申请|退换)。?",
                claim,
            )
            if not parsed:
                continue
            owner, site, action = parsed.groups()
            if addition.rstrip("。") in {
                owner + link + action + pause + "仅在" + site + "受理"
                for link in ("", "的")
                for pause in ("", "，")
            }:
                matches.append(identifier)
        if len(matches) == 1:
            hints.append(
                {
                    "addition_index": index,
                    "reference": matches[0],
                    "relation": "REORDER_REVIEW_ONLY",
                }
            )
        else:
            reasons.append(
                "EVIDENCE_AMBIGUOUS" if matches else "UNSUPPORTED_EXPRESSION"
            )
    if hints:
        reasons.append("REORDER_REVIEW_ONLY")
    return {"reasons": sorted(set(reasons)), "review_hints": hints}


def _check(db, store, tenant, report, receipt, mode):
    findings = []
    conflicts = []
    frozen = False
    edit = shrink = None
    context_audits = []
    shadow_audit = None
    closed_sentence_move = False
    try:
        if not external_receipt_authorized(db, tenant, receipt):
            raise ContentError(
                409,
                "WP13_EXTERNAL_GRANT_INACTIVE",
                "External source authorization is inactive.",
            )
        source, verified_at = current_source(db, store, tenant, report, review=True)
        plan = plan_repo.revision(
            db, UUID(report["decision_id"]), UUID(receipt["plan_id"])
        )
        if plan is None or plan["plan_sha256"] != receipt["plan_hash"]:
            raise ContentError(409, "WP13_PLAN_MISMATCH", "Verification plan changed.")
        archive = load_archive(plan, source)
        is_open = archive.get("operation_profile") == open_slots.PROFILE
        if is_open and len(receipt["patches"]) != len(archive["slots"]):
            raise ContentError(
                409, "WP13_OPEN_SLOT_COUNT", "Every approved open slot must be audited."
            )
        if archive.get("operation_profile") == exec001_source.PROFILE:
            approval = next(
                (
                    r
                    for r in plan_repo.reviews(db, UUID(report["decision_id"]))
                    if str(r["review_id"]) == receipt.get("review_id")
                    and r["plan_id"] == plan["plan_id"]
                ),
                None,
            )
            if approval is None or approval["action"] != "APPROVE":
                raise ContentError(
                    409,
                    "WP13_EXEC001_APPROVAL_REQUIRED",
                    "Missing independent plan approval.",
                )
            if len(receipt["patches"]) != len(archive["slots"]):
                raise ContentError(
                    409,
                    "WP13_EXEC001_PATCH_COUNT",
                    "Each approved source program must be replayed.",
                )
        before = raw_record(db, UUID(receipt["article_version_id"]))
        after = raw_record(db, UUID(receipt["candidate_version_id"]))
        if (
            not before
            or not after
            or before.source_article_id != after.source_article_id
        ):
            raise ContentError(
                409, "WP13_CANDIDATE_MISMATCH", "Missing retained lineage."
            )
        original, candidate = read_verified(store, before), read_verified(store, after)
        db_parent = db.scalar(
            text("""
            SELECT parent_version_id FROM geo_core.article_versions WHERE version_id=:version
              AND origin_type='system_generated' AND structured_meta->>'wp12_isolated'='true'
        """),
            {"version": after.article_version_id},
        )
        if db_parent != before.article_version_id or (
            before.content_sha256 != receipt["source_sha256"]
            or after.content_sha256 != receipt["generated_sha256"]
        ):
            raise ContentError(
                409, "WP13_CANDIDATE_MISMATCH", "Candidate version or hash mismatch."
            )
        ir = parse_source(original, before, archive)
        checked = verify_document(
            original,
            candidate,
            ir,
            archive,
            receipt["patches"],
            UUID(receipt["run_id"]),
        )
        frozen = checked.frozen_intact
        if mode == "OFFLINE_RESEARCH" and is_open:
            authorized = _evidence(db, store, archive)
            shadow_audit = compare_evidence(
                original.decode(),
                candidate.decode(),
                as_of=verified_at,
                evidence=tuple(
                    Evidence(
                        quote.encode(),
                        identifier,
                        True,
                        datetime.fromisoformat(
                            archive["fact_refs"][identifier]["valid_from"]
                        ),
                        datetime.fromisoformat(until)
                        if (until := archive["fact_refs"][identifier]["valid_to"])
                        else None,
                    )
                    for identifier, quote in authorized.items()
                ),
                frozen_intact=frozen,
                formal_conflict=bool(checked.codes),
            )
            if shadow_audit["status"] != "PASS":
                shadow_audit["diagnostics"] = open_evidence_diagnostics(
                    shadow_audit, authorized
                )
                findings.append(
                    Finding("WP13_R1_OPEN_EVIDENCE", shadow_audit["status"], "document")
                )
        elif mode == "OFFLINE_RESEARCH" and ir.input_format in {"markdown", "text"}:
            shadow_audit = independent_audit(
                original, candidate, frozen_intact=frozen, conflict=bool(checked.codes)
            )
            if receipt.get("external_material_id") and len(receipt["patches"]) == 1:
                closed_sentence_move = sentence_move_proof(
                    original, candidate, receipt["patches"][0], shadow_audit
                )
        findings.extend(Finding(code, "BLOCKED", "document") for code in checked.codes)
        if not checked.codes:
            authorized = _evidence(db, store, archive)
            citations = set()
            for patch in receipt["patches"]:
                root = patch["block_id"]
                cited = patch["cited_fact_ids"]
                citations.update(cited)
                if is_open:
                    continue
                if archive.get("operation_profile") == exec001_source.PROFILE:
                    slot = archive["slots"][patch["step_order"] - 1]
                    if patch["operation_id"] == "OP_02B":
                        independent = summary_findings(
                            original, ir, checked.candidate_ir
                        )
                    elif len(cited) == 1 and cited[0] in authorized:
                        independent = numeric_findings(
                            patch["before"],
                            patch["after"],
                            patch["operation_id"],
                            authorized[cited[0]],
                            root,
                        )
                    else:
                        independent = [
                            Finding(
                                "WP13_EXEC001_CONTEXT_AUTHORITY_MISSING",
                                "BLOCKED",
                                root,
                            )
                        ]
                    context_audits.append(
                        {
                            "operation_id": patch["operation_id"],
                            "status": "BLOCKED" if independent else "PASS",
                            "codes": [f.code for f in independent],
                        }
                    )
                    findings.extend(independent)
                    proof = exec001_source.from_slot(
                        original, ir, archive, slot, authorized
                    )
                    if (
                        proof is None
                        or (proof.key, proof.before, proof.after)
                        != (root, patch["before"], patch["after"])
                        or set(cited) != set(slot["allowed_fact_ids"])
                        or digest({"bindings": proof.ledger()})
                        != slot["parameter_values"].get("evidence_digest")
                        or patch["executor_id"] != exec001_source.PROFILE
                        or patch["executor_version"] != exec001_source.VERSION
                    ):
                        findings.append(
                            Finding(
                                "WP13_EXEC001_SOURCE_PROOF_INVALID", "BLOCKED", root
                            )
                        )
                    continue
                # The document gate independently reconstructed the only authorized
                # insertion transform; clause boundaries are its intended change.
                if patch["operation_id"] == OPERATION:
                    continue
                after_text = patch["after"]
                if (
                    archive.get("operation_profile") == SEMANTIC_POLICY
                    and patch["operation_id"] == "ISO_SEMANTIC_0014"
                    and after_text == BOUNDARY_LABEL + patch["before"]
                ):
                    # The earlier independent document check proved the specific
                    # versioned operation and exact unchanged original suffix.
                    after_text = after_text[len(BOUNDARY_LABEL) :]
                changes = compare(
                    patch["before"],
                    after_text,
                    root,
                    approved=authorized,
                    cited=cited,
                )
                # Known project alias edits are still reviewed independently if the
                # fact verifier cannot establish equivalence.
                findings.extend(changes)
            if citations != set(receipt["result"]["cited_fact_ids"]):
                findings.append(
                    Finding("WP13_CITATION_LEDGER_MISMATCH", "BLOCKED", "citations")
                )
            conflicts = cascade_scan.scan(checked.candidate_ir)
            for item in conflicts:
                findings.append(
                    Finding(
                        item["code"],
                        "BLOCKED",
                        f"{item['subject']}:{item['attribute']}",
                    )
                )
            edit = sum(
                patch["amount"]["changed"] for patch in receipt["patches"]
            ) / max(1, len(original.decode()))
            shrink = max(
                0, 1 - len(candidate.decode()) / max(1, len(original.decode()))
            )
    except ContentError as exc:
        findings.append(Finding(exc.code, "BLOCKED", "authorization_or_source"))
    except StorageError:
        findings.append(
            Finding(
                "WP13_RETAINED_OBJECT_UNAVAILABLE", "INSUFFICIENT_EVIDENCE", "document"
            )
        )
    status = disposition(findings, mode)
    roots = group(findings)
    fact_codes = {
        "WP13_FACT_BINDING_CHANGED",
        "WP13_PROTECTED_FACT_REMOVED",
        "WP13_QUALIFICATION_CHANGED",
        "WP13_UNAUTHORIZED_CITATION",
        "WP13_CITATION_SPAN_MISMATCH",
    }
    return result(
        UUID(receipt["run_id"]),
        uuid4(),
        mode,
        deterministic_status=status,
        frozen_blocks_intact=frozen,
        edit_ratio=edit,
        shrink_ratio=shrink,
        violation_codes=sorted({item.code for item in findings}),
        fact_conflict_count=len(
            {item.root for item in findings if item.code in fact_codes}
        ),
        cascade_conflict_count=len(conflicts),
    ) | {
        "candidate_version_id": receipt["candidate_version_id"],
        "decision_id": report["decision_id"],
        "plan_id": receipt["plan_id"],
        "root_causes": roots,
        "cascade": conflicts,
        "validators": {
            **(
                {"independent_shadow": shadow_audit} if shadow_audit is not None else {}
            ),
            **(
                {"closed_sentence_move": {"status": "PASS"}}
                if closed_sentence_move
                else {}
            ),
            "rerank": rerank_cliff.outcome(),
            "vcr": vcr_check.outcome(),
            "nli": {"status": "NOT_RUN"},
            **(
                {
                    "context_claim_audit": {
                        "version": "exec001-wp13-context-v1",
                        "checks": context_audits,
                    }
                }
                if context_audits
                else {}
            ),
        },
    }


def verify(db, store, tenant, report, receipt, key, mode, actor):
    scope_params = {"version": UUID(receipt["candidate_version_id"]), "key": key}
    previous = db.execute(
        text("""
        SELECT audit_detail_jsonb, wp13_mode FROM geo_core.verification_audits
        WHERE wp13_candidate_id=:version AND wp13_request_key=:key
    """),
        scope_params,
    ).one_or_none()
    # Recheck current evidence even for an idempotent read. A revoked plan must
    # not expose its earlier detailed response.
    if previous and external_receipt_authorized(db, tenant, receipt):
        if previous.wp13_mode != mode:
            raise ContentError(
                409, "ERR_IDEMPOTENCY_CONFLICT", "Verification key binds another mode."
            )
        current_source(db, store, tenant, report, review=True)
        return previous.audit_detail_jsonb
    if previous:
        raise ContentError(
            409,
            "WP13_EXTERNAL_GRANT_INACTIVE",
            "External source authorization is inactive.",
        )
    with db.begin_nested():
        data = _check(db, store, tenant, report, receipt, mode)
    params = scope_params | {
        "audit": UUID(data["verification_id"]),
        "decision": UUID(report["decision_id"]),
        "tenant": tenant,
        "project": UUID(report["project_id"]),
        "actor": actor,
        "mode": mode,
        "status": data["deterministic_status"],
        "cascade": data["cascade_conflict_count"],
        "payload": json.dumps(data, ensure_ascii=False, allow_nan=False),
        "isolated_pass": data["deterministic_status"] == "PASS",
    }
    db.execute(
        text("""
        INSERT INTO geo_core.verification_audits(
            audit_id,run_id,tenant_id,fact_gate_passed,cascade_conflicts_cnt,
            human_reviewer_id,audit_detail_jsonb,wp13_candidate_id,wp13_project_id,wp13_request_key,wp13_mode
        ) VALUES (:audit,:decision,:tenant,false,:cascade,:actor,CAST(:payload AS jsonb),
                  :version,:project,:key,:mode)
    """),
        params,
    )
    if data["deterministic_status"] != "PASS":
        db.execute(
            text("""
            INSERT INTO geo_core.failure_cases(tenant_id,run_id,failure_taxonomy,root_cause_jsonb)
            VALUES (:tenant,:decision,:status,jsonb_build_object(
                'verification_id', CAST(:audit AS text), 'candidate_version_id', CAST(:version AS text)))
        """),
            params,
        )
    plan_repo.audit(
        db,
        report,
        actor,
        "WP13_VERIFICATION",
        UUID(receipt["plan_id"]),
        {
            "verification_id": data["verification_id"],
            "outcome": data["deterministic_status"],
        },
    )
    return data
