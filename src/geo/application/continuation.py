"""Internal-only lifecycle for separately approved edits on a retained version chain."""

from collections.abc import Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from hashlib import sha256
from uuid import UUID, uuid4

from pydantic import RootModel
from sqlalchemy import text
from sqlalchemy.engine import Connection

from geo.application import plan_review, verify_candidate
from geo.application.article_diagnosis import (
    DiagnosisConfig,
    DiagnosisRequest,
    LockInput,
    decision_now,
    diagnose,
    write_snapshot,
)
from geo.application.content_errors import ContentError, forbidden
from geo.application.content_models import VersionView
from geo.application.generate_article import _evidence, approved_source, generate
from geo.decision.models import BudgetLimits, DecisionRequest
from geo.decision.plan_models import ReviewRequest
from geo.decision.scheme_zero import plan
from geo.document_processing.ir import parse_document
from geo.generation import open_slots
from geo.generation.generation_models import GenerateRequest
from geo.infrastructure.db.repos import decision_repo, plan_repo
from geo.infrastructure.db.repos.article_repo import (
    _read_version,
    get_article,
    get_version,
)
from geo.infrastructure.db.repos.retention_repo import (
    ancestry,
    raw_record,
    read_verified,
)
from geo.infrastructure.db.repos.workflow_source import _activate
from geo.infrastructure.storage.local_store import LocalStore
from geo.infrastructure.storage.object_store import StorageError
from geo.verification.continuation_numeric import exact_authorized_numeric
from geo.verification.plan002_layout import proven_layout

PROFILES = ("SOURCE_PRESERVING", "KNOWLEDGE_ENHANCED")
OPERATIONS = frozenset(
    {"ISO_AUDIENCE_LAYOUT_001", "OP_02B", "OP_06A", "OP_06B", "OP_11A"}
)


def denied(code: str):
    return ContentError(409, code, "Internal continuation eligibility check failed.")


@dataclass(frozen=True)
class Policy:
    tenant: UUID
    project: UUID
    original: UUID
    operator: str
    reviewers: frozenset[str]
    max_rounds: int = 3
    max_changed: int = 600
    max_added: int = 400
    allow_open_r1: bool = False
    initial_freezes: tuple[LockInput, ...] = ()

    def __post_init__(self):
        if not 1 <= self.max_rounds <= 12 or min(self.max_added, self.max_changed) < 0:
            raise ValueError("Invalid internal continuation limits.")
        if not self.operator or not self.reviewers or self.operator in self.reviewers:
            raise ValueError("Continuation separates operator and reviewer.")


@dataclass(frozen=True)
class Checkpoint:
    version: VersionView
    raw: bytes
    round_index: int
    remaining_changed: int
    remaining_added: int
    freezes: tuple[LockInput, ...]
    history: tuple[dict, ...]


def _retained(db, store, version):
    record = raw_record(db, version.version_id)
    if (
        record is None
        or record.tenant_id != version.tenant_id
        or record.source_article_id != version.source_article_id
        or record.content_sha256 != version.content_sha256
        or record.input_format != "markdown"
    ):
        raise denied("CONTINUATION_RETENTION_MISMATCH")
    return read_verified(store, record)


def proof_kind(
    before: bytes,
    after: bytes,
    receipt: dict,
    audit: dict,
    evidence: dict | None = None,
) -> str:
    independent = audit.get("validators", {}).get("independent_shadow", {})
    if (
        audit["deterministic_status"] == "BLOCKED"
        or not audit["frozen_blocks_intact"]
        or independent.get("status") == "BLOCKED"
    ):
        return "BLOCKED"
    if audit["deterministic_status"] != "PASS":
        return "REVIEW_REQUIRED"
    if independent.get("status") == "PASS":
        return "INDEPENDENT_SEMANTIC_PASS"
    if (
        audit.get("validators", {}).get("closed_sentence_move", {}).get("status")
        == "PASS"
    ):
        return "EXACT_SENTENCE_MOVE_PROOF"
    if (
        independent.get("status") == "REVIEW_REQUIRED"
        and [p["operation_id"] for p in receipt["patches"]]
        == ["ISO_AUDIENCE_LAYOUT_001"]
        and proven_layout(before, after)
    ):
        return "EXACT_LAYOUT_PROOF"
    if independent.get("status") == "REVIEW_REQUIRED" and len(receipt["patches"]) == 1:
        patch = receipt["patches"][0]
        cited = patch["cited_fact_ids"]
        if (
            len(cited) == 1
            and evidence
            and exact_authorized_numeric(
                before, after, patch, evidence.get(cited[0]), independent
            )
        ):
            return "EXACT_AUTHORIZED_NUMERIC_PROOF"
    return "REVIEW_REQUIRED" if independent else "NOT_RUN"


PASSING = {
    "INDEPENDENT_SEMANTIC_PASS",
    "EXACT_LAYOUT_PROOF",
    "EXACT_SENTENCE_MOVE_PROOF",
    "EXACT_AUTHORIZED_NUMERIC_PROOF",
}


def _spent(receipt, *, is_open=False):
    patches = receipt["patches"]
    valid = (
        receipt.get("execution_class") == "ISOLATED_EXTERNAL"
        and 1 <= len(patches) <= 3
        and all(
            patch["executor_id"] == open_slots.PROFILE
            and patch["operation_id"] in open_slots.BY_OPERATION
            for patch in patches
        )
        if is_open
        else len(patches) == 1 and patches[0]["operation_id"] in OPERATIONS
    )
    if not valid:
        raise denied("CONTINUATION_OPERATION_UNAVAILABLE")
    if (
        receipt["is_mock"]
        or receipt["publication_eligible"]
        or receipt["status"] != "SUCCEEDED"
    ):
        raise denied("CONTINUATION_RECEIPT_UNAVAILABLE")
    return sum(p["amount"]["changed"] for p in patches), sum(
        p["amount"]["added"] for p in patches
    )


def _frozen_ir(raw, version):
    return parse_document(
        raw,
        "markdown",
        version_id=version.version_id,
        tenant_id=version.tenant_id,
        source_uri="internal:continuation",
        parser_version="wp08-ir-3",
    )


def _initial_ranges(raw, version, locks):
    """Bootstrap legacy policy locks by unique digest, or explicit exact index."""
    if not locks:
        return set()
    blocks = _frozen_ir(raw, version).blocks
    result = set()
    for lock in locks:
        hits = [
            b
            for b in blocks
            if b.content_sha256 == lock.original_sha256
            and b.source_byte_start is not None
        ]
        if len(hits) > 1:
            hits = [b for b in hits if b.block_index == lock.block_index]
        if len(hits) != 1:
            raise denied("CONTINUATION_FROZEN_RANGE_UNRESOLVED")
        b = hits[0]
        result.add(
            (b.source_byte_start, b.source_byte_end, b.content_sha256, b.block_type)
        )
    return result


def _advance_ranges(before, after, previous, blocks, patches):
    """Carry every approved span through an already verified WP13 patch set."""
    ranges = previous | {
        (b["byte_start"], b["byte_end"], b["sha256"], b["block_type"])
        for b in blocks
        if b["access"] == "FROZEN"
    }
    result = set()
    for start, end, digest, kind in ranges:
        if (
            start is None
            or end is None
            or not 0 <= start <= end <= len(before)
            or sha256(before[start:end]).hexdigest() != digest
        ):
            raise denied("CONTINUATION_FROZEN_RANGE_UNRESOLVED")
        shift = 0
        for patch in patches:
            left, right = patch["original_byte_start"], patch["original_byte_end"]
            if patch["action"] == "insert_after":
                left = right
            if (left == right and start <= left <= end) or (
                left < end and right > start
            ):
                raise denied("CONTINUATION_FROZEN_RANGE_UNRESOLVED")
            if right <= start:
                shift += len(patch["after"].encode()) - len(patch["before"].encode())
        lo, hi = start + shift, end + shift
        if not 0 <= lo <= hi <= len(after) or before[start:end] != after[lo:hi]:
            raise denied("CONTINUATION_FROZEN_RANGE_UNRESOLVED")
        result.add((lo, hi, digest, kind))
    return result


def _freeze_inputs(raw, version, ranges):
    if not ranges:
        return ()
    hits = {}
    for b in _frozen_ir(raw, version).blocks:
        key = (b.source_byte_start, b.source_byte_end, b.content_sha256, b.block_type)
        hits.setdefault(key, []).append(b)
    result = []
    previous_end = -1
    for key in sorted(ranges, key=lambda r: (r[0], -r[1], r[3])):
        start, end, digest, _ = key
        if len(hits.get(key, ())) != 1:
            raise denied("CONTINUATION_FROZEN_RANGE_UNRESOLVED")
        # An exact frozen table encloses rows and cells. Verify each above, but
        # send only maximal disjoint byte spans to WP08's non-overlap contract.
        if end <= previous_end:
            continue
        if start < previous_end or len(result) >= 100:
            raise denied("CONTINUATION_FROZEN_RANGE_UNRESOLVED")
        result.append(
            LockInput(
                block_index=hits[key][0].block_index,
                original_sha256=digest,
                reason="Retain an approved prior freeze",
            )
        )
        previous_end = end
    return tuple(result)


@contextmanager
def checkpoint(
    db: Connection, store: LocalStore, policy: Policy, version_id: UUID
) -> Iterator[Checkpoint]:
    # Configured service only. This module registers no HTTP routes.
    if type(store) is not LocalStore:
        raise forbidden()
    org = get_version(db, policy.original)
    if (org.tenant_id, org.project_id) != (
        policy.tenant,
        policy.project,
    ) or org.source_type != "human_original":
        raise forbidden()
    allowed = db.scalar(
        text("""
        SELECT project_config->'isolated_unpublished'='true'::jsonb
        FROM geo_core.content_portfolios WHERE portfolio_id=:project AND tenant_id=:tenant
    """),
        {"project": policy.project, "tenant": policy.tenant},
    )
    if allowed is not True:
        raise forbidden()
    plan_repo.lock(db, f"geo.wp04.articles:{policy.tenant}")
    if get_article(db, org.source_article_id).version_id != org.version_id:
        raise denied("CONTINUATION_ORIGINAL_STALE")
    chain = ancestry(db, version_id)
    if chain[0] != org.version_id:
        raise forbidden()
    if len(chain) - 1 > policy.max_rounds:
        raise denied("CONTINUATION_ROUND_LIMIT")
    versions = {}
    retained = _retained(db, store, org)
    head = org
    changed = added = 0
    freezes = _initial_ranges(retained, org, policy.initial_freezes)
    trace = []
    with _activate(db, org.version_id, versions):
        for ident in chain[1:]:
            node = _read_version(db, ident, None, isolated=True)
            if (
                node.tenant_id,
                node.project_id,
                node.source_article_id,
                node.root_family_id,
            ) != (
                org.tenant_id,
                org.project_id,
                org.source_article_id,
                org.root_family_id,
            ) or node.parent_version_id != head.version_id:
                raise forbidden()
            report, receipt = verify_candidate.scope(
                db, policy.tenant, policy.project, ident, writing=False
            )
            history = verify_candidate.history(db, ident)
            if (
                not history
                or history[-1]["mode"] != "OFFLINE_RESEARCH"
                or history[-1]["deterministic_status"] != "PASS"
            ):
                raise denied("CONTINUATION_WP13_REQUIRED")
            plan_request = GenerateRequest(
                project_id=policy.project,
                plan_id=UUID(receipt["plan_id"]),
                expected_plan_hash=receipt["plan_hash"],
            )
            archive, review = approved_source(
                db, store, policy.tenant, report, plan_request
            )
            if (
                str(review["review_id"]) != receipt["review_id"]
                or receipt["plan_revision"] != archive["plan_revision"]
                or review["actor_id"] not in policy.reviewers
            ):
                raise denied("CONTINUATION_APPROVAL_CHANGED")
            delta, extra = _spent(
                receipt, is_open=archive.get("operation_profile") == open_slots.PROFILE
            )
            changed += delta
            added += extra
            here = _retained(db, store, node)
            fresh = verify_candidate._check(
                db, store, policy.tenant, report, receipt, "OFFLINE_RESEARCH"
            )
            verdict = proof_kind(
                retained, here, receipt, fresh, _evidence(db, store, archive)
            )
            if verdict not in PASSING:
                raise denied("CONTINUATION_CURRENT_VERIFICATION_FAILED")
            freezes = _advance_ranges(
                retained, here, freezes, archive["blocks"], receipt["patches"]
            )
            _freeze_inputs(here, node, freezes)
            trace.append(
                {
                    "candidate": str(ident),
                    "parent": str(head.version_id),
                    "run_id": receipt["run_id"],
                    "plan_id": receipt["plan_id"],
                    "plan_revision": receipt["plan_revision"],
                    "verification_id": history[-1]["verification_id"],
                    "approval_id": receipt["review_id"],
                    "proof": verdict,
                    "source_sha256": sha256(retained).hexdigest(),
                    "generated_sha256": node.content_sha256,
                    "facts": archive["fact_refs"],
                    "strategy_versions": archive["strategy_versions"]
                    if "strategy_versions" in archive
                    else {
                        slot["strategy_id"]: slot["strategy_version"]
                        for slot in archive["slots"]
                    },
                }
            )
            versions[ident] = node
            head, retained = node, here
        if changed > policy.max_changed or added > policy.max_added:
            raise denied("CONTINUATION_BUDGET_EXCEEDED")
        yield Checkpoint(
            head,
            retained,
            len(chain) - 1,
            policy.max_changed - changed,
            policy.max_added - added,
            _freeze_inputs(retained, head, freezes),
            tuple(trace),
        )


def _budget(source):
    limit = min(
        2000, source.remaining_changed * 10000 // max(1, len(source.raw.decode()))
    )
    return BudgetLimits(
        steps=1,
        edit_basis_points=limit,
        added_chars=min(700, source.remaining_added),
        cost_cny_1e4=1000,
    )


def prepare(db, store, policy, version, profile, *, query_id=None, query=None):
    """Persist WP08 and WP10, then create a separate pending WP11 plan."""
    if profile not in PROFILES and not (
        policy.allow_open_r1 and profile == open_slots.MODE
    ):
        raise forbidden()
    with checkpoint(db, store, policy, version) as source:
        if source.round_index >= policy.max_rounds:
            raise denied("CONTINUATION_ROUND_LIMIT")
        at = decision_now(db)
        payload = DiagnosisRequest(
            article_version_id=version,
            project_id=policy.project,
            query_id=query_id,
            diagnosis_config=DiagnosisConfig(
                parser_version="wp08-ir-3", freezes=source.freezes
            ),
        )
        scoped_terms = ()
        if profile == open_slots.MODE:
            if not db.scalar(
                text(
                    "SELECT geo_core.matches_pilot002_query(:project,:query,:supplied,:at)"
                ),
                {
                    "project": policy.project,
                    "query": query_id,
                    "supplied": query,
                    "at": at,
                },
            ):
                raise forbidden()
            from geo.application.hybrid_retrieval import tokenize

            scoped_terms = tuple(dict.fromkeys(tokenize(query)))
        diagnosis = diagnose(
            db,
            store,
            source.version.source_article_id,
            payload,
            decided_at=at,
            query_terms=scoped_terms,
        )
        write_snapshot(
            db, policy.tenant, source.version.source_article_id, payload, diagnosis
        )
        req = DecisionRequest(
            project_id=policy.project,
            article_version_id=version,
            feature_snapshot_id=diagnosis["diagnosis_id"],
            query_id=query_id,
            query_intent="definition" if not query_id else None,
            optimization_mode=profile,
            semantic_query=query if profile == open_slots.MODE else None,
            budget=(
                _budget(source).model_copy(update={"steps": 3})
                if profile == open_slots.MODE
                else _budget(source)
            ),
        )
        run, trace = uuid4(), uuid4()
        decision_repo.enqueue(
            db, policy.tenant, run, trace, source.version.source_article_id, req
        )
        report = plan(db, store, policy.tenant, req)
        report.update(decision_id=str(run), trace_id=str(trace))
        report = RootModel(report).model_dump(mode="json")
        decision_repo.persist(db, report)
        decision_repo.settle_ticket(db, run, "DECIDED")
        scoped = plan_repo.scope(
            db, tenant=policy.tenant, project=policy.project, run=run, writing=True
        )
        bound, now = plan_review.current_source(
            db, store, policy.tenant, scoped, review=True
        )
        _, plan_id = plan_review.create(db, bound, now)
        row = plan_repo.revision(db, run, plan_id)
        return {
            "round_index": source.round_index + 1,
            "history": source.history,
            "remaining_changed": source.remaining_changed,
            "remaining_added": source.remaining_added,
            "diagnosis": diagnosis,
            "report": report,
            "plan": plan_review.plan_view(db, row, bound, current=True),
        }


@contextmanager
def _pending(db, store, policy, run, request):
    if request.project_id != policy.project:
        raise forbidden()
    report = plan_repo.scope(
        db, tenant=policy.tenant, project=policy.project, run=run, writing=True
    )
    if report["mode"] != "OFFLINE_SIMULATION":
        raise forbidden()
    ticket = decision_repo.get_ticket(db, policy.tenant, run)
    profile = ticket["request_jsonb"].get("optimization_mode")
    open_mode = policy.allow_open_r1 and profile == open_slots.MODE
    if profile not in PROFILES and not open_mode:
        raise forbidden()
    with checkpoint(db, store, policy, UUID(report["article_version_id"])) as source:
        current = plan_repo.latest(db, run)
        if source.round_index >= policy.max_rounds:
            raise denied("CONTINUATION_ROUND_LIMIT")
        if (
            current is None
            or current["plan_id"] != request.plan_id
            or current["plan_sha256"] != request.expected_plan_hash
        ):
            raise denied("CONTINUATION_PLAN_CHANGED")
        slots = current["archive"]["slots"]
        if not slots or (
            open_mode
            and any(
                slot["operation_id"] not in open_slots.BY_OPERATION for slot in slots
            )
            or not open_mode
            and (len(slots) != 1 or slots[0]["operation_id"] not in OPERATIONS)
        ):
            raise denied("CONTINUATION_OPERATION_UNAVAILABLE")
        if (
            sum(slot["budget"]["max_changed_chars"] for slot in slots)
            > source.remaining_changed
            or sum(slot["budget"]["max_added_chars"] for slot in slots)
            > source.remaining_added
        ):
            raise denied("CONTINUATION_BUDGET_EXCEEDED")
        yield report, source


def approve(db, store, policy, run, request: ReviewRequest, *, actor: str):
    """Trusted caller supplies an authenticated isolated reviewer principal."""
    if actor not in policy.reviewers or request.action != "APPROVE":
        raise forbidden()
    with _pending(db, store, policy, run, request) as (report, _):
        bound, now = plan_review.current_source(
            db, store, policy.tenant, report, review=True
        )
        return plan_review.review(db, bound, now, actor, request)


def execute(
    db,
    store,
    policy,
    run,
    request: GenerateRequest,
    *,
    key: str,
    external=None,
    pilot=None,
):
    if request.external_material_id is not None and (
        not policy.allow_open_r1 or external is None
    ):
        raise forbidden()
    with _pending(db, store, policy, run, request) as (report, source):
        archive, review = approved_source(db, store, policy.tenant, report, request)
        if review["actor_id"] not in policy.reviewers:
            raise forbidden()
        receipt = generate(
            db,
            store,
            policy.tenant,
            report,
            request,
            key,
            policy.operator,
            external=external,
            pilot=pilot,
        )
        if receipt["status"] != "SUCCEEDED":
            if archive.get("operation_profile") == open_slots.PROFILE:
                return {
                    "round_index": source.round_index + 1,
                    "receipt": receipt,
                    "proof": receipt["status"],
                    "can_continue": False,
                }
            raise denied("CONTINUATION_EXECUTION_FAILED")
        _spent(receipt, is_open=archive.get("operation_profile") == open_slots.PROFILE)
        candidate = UUID(receipt["candidate_version_id"])
        wp13 = verify_candidate.verify(
            db,
            store,
            policy.tenant,
            report,
            receipt,
            f"{key}:wp13",
            "OFFLINE_RESEARCH",
            policy.operator,
        )
        raw = _retained(db, store, _read_version(db, candidate, None, isolated=True))
        proof = proof_kind(
            source.raw, raw, receipt, wp13, _evidence(db, store, archive)
        )
        return {
            "round_index": source.round_index + 1,
            "receipt": receipt,
            "verification": wp13,
            "proof": proof,
            "can_continue": proof in PASSING,
            "text": raw.decode(),
            "publication_eligible": False,
        }


@dataclass(frozen=True)
class FinalSelection:
    version: UUID | None
    content: bytes | None
    trace: tuple[tuple[str, str], ...]


def select_current(db, store, policy, version: UUID, eligible: frozenset[UUID]):
    """Recheck the preferred version, then older ancestors, before returning bytes."""
    checks = []
    try:
        chain = ancestry(db, version)
    except StorageError:
        return FinalSelection(
            None, None, ((str(version), "RETAINED_LINEAGE_UNAVAILABLE"),)
        )
    if chain[0] != policy.original:
        raise forbidden()
    for ident in reversed(chain):
        if ident not in eligible and ident != policy.original:
            checks.append((str(ident), "UNSELECTED_BY_EVALUATION"))
            continue
        try:
            with checkpoint(db, store, policy, ident) as current:
                checks.append((str(ident), "CURRENTLY_AUTHORIZED"))
                return FinalSelection(ident, current.raw, tuple(checks))
        except ContentError as exc:
            checks.append((str(ident), exc.code))
        except StorageError:
            checks.append((str(ident), "RETAINED_OBJECT_UNAVAILABLE"))
    return FinalSelection(None, None, tuple(checks))
