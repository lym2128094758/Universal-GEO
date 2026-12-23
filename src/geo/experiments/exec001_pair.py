"""Hold E1/E3 observations only for genuine, WP13-verified automatic candidates."""

from datetime import UTC, datetime, timedelta
from hashlib import sha256
from time import perf_counter
from uuid import UUID, uuid4, uuid5

from sqlalchemy import text

from geo.document_processing.knowledge_chunking import ChunkPolicy, slice_document
from geo.experiments.context_packing import Packing, Passage, Span, pack
from geo.experiments.fact_metrics import Evidence, Reference, evaluate
from geo.experiments.local_pilot_retrieval import LocalIndex, rank
from geo.experiments.pilot001 import ranking_summary
from geo.experiments.provenance import digest
from geo.experiments.registration import Observation, Protocol, RunState
from geo.experiments.runner import session
from geo.infrastructure.db.repos import research_runs as ledger
from geo.infrastructure.db.repos.generation_repo import candidate_receipt
from geo.infrastructure.db.repos.retention_repo import raw_record, read_verified
from geo.infrastructure.storage.object_store import ObjectStore


def _checked(db, store, candidate, scope):
    receipt = candidate_receipt(db, candidate)
    if receipt is None or (
        receipt["project_id"] != str(scope.project_id)
        or receipt["status"] != "SUCCEEDED"
        or receipt["is_mock"]
        or receipt["execution_class"] != "DETERMINISTIC_PROGRAM"
        or not receipt["patches"]
        or any(
            p["executor_id"] != "geo-exec001-deterministic-v1"
            for p in receipt["patches"]
        )
    ):
        raise ValueError(
            "Only source-bound automatic candidates enter this experiment."
        )
    audit = db.scalar(
        text("""
        SELECT audit_detail_jsonb FROM geo_core.verification_audits
        WHERE wp13_candidate_id=:candidate ORDER BY audited_at DESC, audit_id DESC LIMIT 1
    """),
        {"candidate": candidate},
    )
    if audit is None or (
        audit["deterministic_status"] != "PASS"
        or not audit["frozen_blocks_intact"]
        or audit["plan_id"] != receipt["plan_id"]
    ):
        raise ValueError("An independent WP13 deterministic pass is required.")
    cited = {fact for patch in receipt["patches"] for fact in patch["cited_fact_ids"]}
    if cited:
        current = set(
            db.scalars(
                text("""
            SELECT f.claim_id::text FROM geo_core.factual_claims f
            JOIN geo_core.active_materials m ON m.material_id=f.source_material_id
              AND m.project_id=f.project_id AND m.tenant_id=f.tenant_id
            WHERE f.project_id=:project AND f.claim_id=ANY(CAST(:ids AS uuid[]))
              AND f.claim_status='ACTIVE' AND f.source_tier IN ('A','B') AND m.corpus_zone='fact'
              AND f.valid_period @> statement_timestamp() AND f.sys_period @> statement_timestamp()
              AND NOT EXISTS (SELECT 1 FROM geo_core.restricted_material_versions r
                              WHERE r.version_id=m.article_version_id)
        """),
                {"project": scope.project_id, "ids": sorted(cited)},
            )
        )
        if current != cited:
            raise ValueError("Cited evidence is no longer authorized for observation.")
    original = UUID(receipt["article_version_id"])
    docs = {}
    for arm, version, hash_field in (
        ("G00", original, "source_sha256"),
        ("AUTO", candidate, "generated_sha256"),
    ):
        retained = raw_record(db, version)
        if retained is None or retained.content_sha256 != receipt[hash_field]:
            raise ValueError("A retained version is missing or changed.")
        docs[arm] = read_verified(store, retained).decode()
    return receipt, audit, original, docs


def _scope_ranks(db, docs, competitors, query, facts, provider):
    policy = ChunkPolicy(chunk_size=300, min_chunk_size=80, chunk_overlap=30)
    pools = {}
    payload = {query}
    for arm, body in docs.items():
        articles = {"target": body, **competitors}
        chunks = {
            f"{key}/{c.chunk_index}": c
            for key, article in articles.items()
            for c in slice_document(article, policy)
        }
        pools[arm] = articles, chunks
        payload.update(articles.values())
        payload.update(c.chunk_text for c in chunks.values())
    index = LocalIndex(db, provider, payload, storage="vector") if provider else None
    output = {}
    original_facts = {}
    for arm, (articles, chunks) in pools.items():
        article_ranks = rank(query, articles, index)
        chunk_ranks = rank(
            query, {k: item.chunk_text for k, item in chunks.items()}, index
        )
        output[arm] = {}
        for method, ranked in chunk_ranks.items():
            evidence = []
            passages = []
            for item in ranked:
                key = item["key"]
                chunk = chunks[key]
                accepted = {}
                wrong = set()
                for fact, (quote, qualifiers) in facts.items():
                    # Independent, predeclared acceptable literal witnesses.
                    matches = [
                        (chunk.chunk_text.find(q), q)
                        for q in quote
                        if q in chunk.chunk_text
                    ]
                    if not matches:
                        continue
                    if not key.startswith("target/"):
                        wrong.add(fact)
                        continue
                    position, excerpt = min(matches)
                    start = len(chunk.chunk_text[:position].encode())
                    accepted[fact] = Span(fact, start, start + len(excerpt.encode()))
                recognized = {
                    name
                    for fact in accepted
                    for name, clause in facts[fact][1].items()
                    if clause in chunk.chunk_text
                }
                evidence.append(
                    Evidence(
                        key,
                        chunk.token_count,
                        frozenset(accepted),
                        frozenset(recognized),
                        frozenset(wrong),
                    )
                )
                passages.append(
                    Passage(
                        key,
                        chunk.chunk_text,
                        tuple(accepted.values()),
                        role="target" if key.startswith("target/") else "competitor",
                    )
                )
            if arm == "G00":
                original_facts[method] = frozenset().union(
                    *(e.facts for e in evidence[:3])
                )
            reference = Reference(
                frozenset(facts),
                frozenset(q for _, qualifiers in facts.values() for q in qualifiers),
                original_facts[method],
            )
            output[arm][method] = {
                "article_ranks": article_ranks[method],
                "chunk_ranks": ranked,
                "article": ranking_summary(
                    [x["key"] for x in article_ranks[method]], {"target": 1}
                ),
                "chunk": ranking_summary(
                    [x["key"] for x in ranked],
                    {x.chunk_id: 1 for x in evidence if x.facts},
                ),
                "evidence": {
                    str(k): evaluate(evidence, reference, k=k, budget=120)
                    for k in (1, 3, 5)
                },
                "packing": pack(passages, 120, Packing.SKIP_OVERSIZED),
            }
    return output, index.snapshot if index else None


def record_pair(
    engine,
    store: ObjectStore,
    tenant,
    project,
    candidate,
    *,
    query,
    facts,
    competitors,
    provider=None,
):
    if not facts or not competitors or "target" in competitors:
        raise ValueError(
            "Frozen nonempty references and fixed candidate pool are required."
        )
    output = {}
    for environment in ("E1", "E3"):
        scope = ledger.RunScope(tenant, project, uuid4())
        with session(engine, scope) as db:
            receipt, audit, original, docs = _checked(db, store, candidate, scope)
            family = UUID(receipt["root_family_id"])
            stamp = datetime.now(UTC)
            protocol = Protocol(
                experiment_id=uuid5(scope.run_id, "exec001"),
                revision=1,
                creator="exec001-isolated-runner",
                hypothesis="Source-bound automatic candidate preserves evidence and changes local evidence availability",
                strategy_versions={
                    x["strategy_id"]: x["strategy_version"]
                    for x in receipt["fact_checks"]
                },
                executor_version="geo-exec001-deterministic-v1",
                environment=environment,
                source="OFFLINE_LOCAL",
                allocation="within_family",
                families={family: "synthetic"},
                versions={family: {"G00": original, "AUTO": candidate}},
                arms=("G00", "AUTO"),
                query_versions={"q": "frozen-v1"},
                query_families={"q": family},
                query_pool_version="geo-exec001-frozen-pairs-v1",
                platform="local_rag",
                surface_type="local_offline",
                model_version=provider.provider_version
                if provider and environment == "E3"
                else "deterministic",
                real_model=provider is not None and environment == "E3",
                window_start=stamp - timedelta(minutes=1),
                window_end=stamp + timedelta(hours=1),
                primary=("fact_coverage@3",)
                if environment == "E3"
                else ("source_safety",),
                safeguards=("FROZEN_BYTES", "WP13"),
                repeats=1,
                minimum_families=1,
                seed=42,
                manifest_artifact_hash=digest(
                    {"query": query, "facts": facts, "competitors": competitors}
                ),
                stopping_rule="One deterministic evaluation per arm; no causal or platform inference",
            )
            ledger.register(db, scope, protocol)
            for state in (
                RunState.REGISTERED,
                RunState.PENDING_APPROVAL,
                RunState.APPROVED,
                RunState.RUNNING,
            ):
                ledger.transition(
                    db,
                    scope,
                    state,
                    actor="exec001-isolated-auditor",
                    reason="TEST_ONLY_SEPARATE_ROLE",
                )
            started = perf_counter()
            if environment == "E3":
                observations, vector_hash = _scope_ranks(
                    db, docs, competitors, query, facts, provider
                )
            else:
                observations = {
                    arm: {
                        "doc_sha256": sha256(body.encode()).hexdigest(),
                        "wp13": audit
                        if arm == "AUTO"
                        else {"state": "ORIGINAL_REFERENCE"},
                    }
                    for arm, body in docs.items()
                }
                vector_hash = None
            compute_seconds = perf_counter() - started
            assignments = db.execute(
                text("""
                SELECT assignment_id,article_version_id,arm_id FROM geo_core.exp_assignments
                WHERE run_id=:run ORDER BY arm_id
            """),
                {"run": scope.run_id},
            ).all()
            for item in assignments:
                artifact = observations[item.arm_id]
                method = "rrf" if provider else "bm25"
                if environment == "E3":
                    metrics = {
                        k: v["value"]
                        for k, v in artifact[method]["evidence"]["3"]["metrics"].items()
                        if v["value"] is not None
                    }
                else:
                    metrics = (
                        {"deterministic_source_preservation": 1.0}
                        if item.arm_id == "AUTO"
                        else {}
                    )
                obs = Observation(
                    assignment_id=item.assignment_id,
                    article_version_id=item.article_version_id,
                    query_id="q",
                    repeat_index=0,
                    state="OBSERVED",
                    metrics=metrics,
                    artifact_hash=digest(artifact),
                )
                ledger.record(
                    db, scope, obs, request_id=uuid5(item.assignment_id, "q"), attempt=1
                )
            settled = ledger.settle(db, scope, actor="exec001-isolated-auditor")
            replay = ledger.replay(db, scope)
            output[environment] = {
                "protocol": protocol.model_dump(mode="json"),
                "run_id": str(scope.run_id),
                "preregistration_sha256": protocol.preregistration_hash,
                "verification_id": audit["verification_id"],
                "plan_id": receipt["plan_id"],
                "generation_run_id": receipt["run_id"],
                "settled": settled,
                "observation_hashes": [x.artifact_hash for x in replay],
                "observations": observations,
                "vector_hash": vector_hash,
                "compute_seconds": compute_seconds,
                "query": query,
                "paired_source": "ISOLATED_DETERMINISTIC",
                "competitor_sha256": digest(competitors),
                "source_lengths": {arm: len(body) for arm, body in docs.items()},
            }
    return output
