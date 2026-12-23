"""Real PostgreSQL continuation through independently approved plans."""

import json
import os
from pathlib import Path
from uuid import UUID, uuid4

import pytest
from sqlalchemy import text
from test_article_diagnosis import _confirm, _draft, _reviewed_material
from test_geo_exec001_pipeline import ASSET, ENTITY, QUOTE, actor, joint_article, setup
from test_r3_audience_pipeline import AUDIENCE
from test_shadow_planning import scoped

from geo.application import continuation as lane
from geo.application.content_errors import ContentError
from geo.decision.plan_models import ReviewRequest
from geo.generation.generation_models import GenerateRequest
from geo.infrastructure.storage.config import open_store

_ = actor


def prepare_options(wp04, store, policy, version, *, query_id=None):
    rows = []
    for profile in lane.PROFILES:
        with scoped(wp04, policy.tenant, policy.project) as db:
            data = lane.prepare(db, store, policy, version, profile, query_id=query_id)
        rows.append(data)
    return rows


def best_option(rows):
    eligible = [r for r in rows if len(r["plan"]["slots"]) == 1]

    def key(row):
        # Compare the same deterministic score field, with edit cost and NO_OP recorded separately.
        selected = set(row["report"]["selected_strategies"])
        return (
            -sum(
                x["score"]["raw_rank_score"]
                for x in row["report"]["candidate_strategy_pool"]
                if x["strategy_id"] in selected
            ),
            row["plan"]["slots"][0]["budget"]["max_changed_chars"],
            row["plan"]["slots"][0]["operation_id"],
        )

    return min(eligible, key=key, default=None)


def apply(wp04, store, policy, row):
    prepared = row["plan"]
    request = GenerateRequest(
        project_id=policy.project,
        plan_id=UUID(prepared["plan"]["plan_id"]),
        expected_plan_hash=prepared["plan_hash"],
    )
    run = UUID(row["report"]["decision_id"])
    with (
        scoped(wp04, policy.tenant, policy.project) as db,
        pytest.raises(ContentError, match="approval"),
    ):
        lane.execute(db, store, policy, run, request, key="unapproved")
    review = ReviewRequest(
        **request.model_dump(exclude={"external_material_id"}),
        action="APPROVE",
        reason="Isolated synthetic document review",
    )
    with scoped(wp04, policy.tenant, policy.project) as db:
        lane.approve(db, store, policy, run, review, actor="continuation-reviewer")
    with scoped(wp04, policy.tenant, policy.project) as db:
        return lane.execute(db, store, policy, run, request, key=str(uuid4()))


@pytest.mark.parametrize("with_numeric", [False, True])
def test_real_continuation_never_opens_public_read(wp04, actor, reviews, with_numeric):
    body = (ASSET / "geo_exec001_education.md").read_text(encoding="utf8").strip()
    if with_numeric:
        body = joint_article()
    body += "\n\n### 预约资格\n\n" + AUDIENCE
    project, headers, article = setup(
        wp04, actor, "continuation-r1", body, entity=ENTITY if with_numeric else None
    )
    material = None
    if with_numeric:
        material = _reviewed_material(wp04, reviews, project, article)
        _confirm(
            wp04,
            reviews,
            _draft(
                wp04,
                reviews,
                project,
                material,
                body,
                QUOTE,
                "condition_spec",
                18,
                subject=ENTITY,
                unit="小时",
            ),
        )
    tenant, project_id = wp04.tenants[0], UUID(project["project_id"])
    original = UUID(article["version_id"])
    store = open_store(tenant)
    policy = lane.Policy(
        tenant,
        project_id,
        original,
        "continuation-operator",
        frozenset({"continuation-reviewer"}),
    )
    records = []
    version = original
    for i in range(3):
        rows = prepare_options(wp04, store, policy, version)
        choice = best_option(rows)
        if choice is None:
            records.append({"options": rows, "stop": "NO_OP"})
            break
        result = apply(wp04, store, policy, choice)
        version = UUID(result["receipt"]["candidate_version_id"])
        records.append({"options": rows, "result": result})
        assert result["round_index"] == i + 1
        assert (
            result["receipt"]["article_version_id"]
            != result["receipt"]["candidate_version_id"]
        )
        opaque = wp04.client.get(
            f"/article-versions/{version}", headers=headers(str(uuid4()))
        )
        assert opaque.status_code == 403
        ordinary = wp04.client.post(
            f"/articles/{article['source_article_id']}/diagnose",
            headers=headers(str(uuid4())) | {"X-GEO-Continuation": "true"},
            json={"project_id": str(project_id), "article_version_id": str(version)},
        )
        assert ordinary.status_code == 403
        if not result["can_continue"]:
            break
    if with_numeric and len(records) == 3 and all("result" in r for r in records):
        with (
            scoped(wp04, tenant, project_id) as db,
            pytest.raises(ContentError, match="eligibility"),
        ):
            lane.prepare(db, store, policy, version, "SOURCE_PRESERVING")
        revoked = wp04.client.post(
            f"/materials/{material}/revoke",
            json={"reason": "Synthetic checkpoint revocation"},
            headers=reviews("continuation-revoke"),
        )
        assert revoked.status_code == 200
        with (
            scoped(wp04, tenant, project_id) as db,
            pytest.raises(ContentError),
            lane.checkpoint(db, store, policy, version),
        ):
            pytest.fail("Revoked checkpoint cannot be opened")
    if output := os.getenv("GEO_CONTINUATION_OUTPUT"):
        path = Path(output)
        path.mkdir(parents=True, exist_ok=True)
        (
            path / ("three-round-chain.json" if with_numeric else "retained-chain.json")
        ).write_text(
            json.dumps(
                {"original": body, "rounds": records},
                ensure_ascii=False,
                default=str,
                indent=2,
            ),
            encoding="utf8",
        )
    assert sum("result" in x for x in records) >= (3 if with_numeric else 2)
    assert all(x["result"]["can_continue"] for x in records if "result" in x)


def tokenizer_offsets():
    from tokenizers import Tokenizer

    cache = Path.home() / ".cache/huggingface/hub"
    source = next(
        cache.glob("models--gpahal--bge-m3-onnx-int8/snapshots/*/tokenizer.json"), None
    )
    if source:
        tokenizer = Tokenizer.from_file(str(source))
        return (
            lambda body: tokenizer.encode(body, add_special_tokens=False).offsets,
            source.parent.name,
        )
    return lambda body: [
        (i, i + 1) for i in range(len(body))
    ], "UNICODE_CODEPOINT_FALLBACK"


def evaluate_candidate(wp04, store, policy, original, case, records):
    from dataclasses import asdict

    from geo.experiments.continuation_eval import VERSION, net, observe

    offsets, revision = tokenizer_offsets()
    evidence = tuple(case["reference"]["required_exact_clauses"])
    baseline, root_spans = observe(original, evidence, offsets=offsets)
    evaluation = [
        {
            "round": 0,
            "version": str(policy.original),
            "measure": asdict(baseline),
            "spans_chars": root_spans,
            "net": 0.0,
            "kind": "NO_OP",
        }
    ]
    edits = 0
    eligible = set()
    for row in records:
        if not (result := row.get("result")):
            continue
        raw = result["text"]
        metrics, spans = observe(raw, evidence, offsets=offsets)
        patches = result["receipt"]["patches"]
        edits += sum(p["amount"]["changed"] for p in patches)
        vid = UUID(result["receipt"]["candidate_version_id"])
        operations = [p["operation_id"] for p in patches]
        stage = {
            "OP_02B": "SUBSTANTIVE_STRUCTURE",
            "ISO_AUDIENCE_LAYOUT_001": "LAYOUT_ONLY",
            "OP_06A": "AUTHORIZED_FACT_REPAIR",
            "OP_06B": "AUTHORIZED_FACT_REPAIR",
        }
        score = (
            net(original, raw, baseline, metrics, edits)
            if result["can_continue"]
            else None
        )
        if score is not None and score > 0:
            eligible.add(vid)
        evaluation.append(
            {
                "round": result["round_index"],
                "version": str(vid),
                "measure": asdict(metrics),
                "spans_chars": spans,
                "net": score,
                "kind": stage.get(operations[0], "PENDING_CLASSIFICATION"),
            }
        )
    preferred = max(
        (row for row in evaluation if row["net"] is not None),
        key=lambda row: (row["net"], -row["round"]),
    )
    with scoped(wp04, policy.tenant, policy.project) as db:
        final = lane.select_current(
            db, store, policy, UUID(preferred["version"]), frozenset(eligible)
        )
    return {
        "policy": VERSION,
        "tokenizer_revision": revision,
        "rows": evaluation,
        "selected_version": str(final.version) if final.version else None,
        "revalidation": final.trace,
        "final": final.content.decode() if final.content else None,
        "final_gain": next(
            (s["net"] for s in evaluation if s["version"] == str(final.version)), None
        ),
        "no_op": final.version == policy.original,
        "single_round_independent_proxy": evaluation[1]["net"]
        if len(evaluation) > 1
        else 0.0,
    }


def test_continuation_business_cohort(wp04, actor, reviews, tmp_path):
    import sys

    sys.path.insert(0, str(Path("scripts").resolve()))
    from geo_continuation_briefs import briefs

    out = Path(os.getenv("GEO_CONTINUATION_COHORT", str(tmp_path)))
    out.mkdir(parents=True, exist_ok=True)
    corpus = list(briefs())
    assert len(corpus) == 24
    for case in corpus:
        original = case["source"]
        authority = case["approved"]
        project, _, article = setup(
            wp04,
            actor,
            "brief-" + case["id"],
            original,
            entity=authority["entity"] if authority else None,
        )
        if authority:

            def case_review(key, case_id=case["id"]):
                return reviews(f"brief-{case_id}-{key}")

            material = _reviewed_material(wp04, case_review, project, article)
            _confirm(
                wp04,
                case_review,
                _draft(
                    wp04,
                    case_review,
                    project,
                    material,
                    original,
                    authority["quote"],
                    "condition_spec",
                    authority["value"],
                    subject=authority["entity"],
                    unit=authority["unit"],
                ),
            )
        tenant = wp04.tenants[0]
        policy = lane.Policy(
            tenant,
            UUID(project["project_id"]),
            UUID(article["version_id"]),
            "continuation-operator",
            frozenset({"continuation-reviewer"}),
        )
        store = open_store(tenant)
        # Query registration is fixture setup, using the same trusted import
        # boundary as the existing five-question harness.
        with wp04.db.begin() as db:
            cluster = db.scalar(
                text(
                    "INSERT INTO geo_core.query_clusters (tenant_id,cluster_name,intent_type) "
                    "VALUES (:tenant,:name,:intent) RETURNING query_cluster_id"
                ),
                {"tenant": tenant, "name": case["id"], "intent": "definition"},
            )
            query_id = db.scalar(
                text(
                    "INSERT INTO geo_core.user_queries (tenant_id,query_cluster_id,raw_user_query) "
                    "VALUES (:tenant,:cluster,:query) RETURNING query_id"
                ),
                {"tenant": tenant, "cluster": cluster, "query": case["query"]},
            )
        version = policy.original
        records = []
        for _ in range(policy.max_rounds):
            options = prepare_options(wp04, store, policy, version, query_id=query_id)
            row = best_option(options)
            entry = {"options": options}
            records.append(entry)
            if row is None:
                entry["stop"] = "NO_APPROVABLE_ACTION"
                break
            try:
                result = apply(wp04, store, policy, row)
            except ContentError as exc:
                entry["stop"] = exc.code
                break
            version = UUID(result["receipt"]["candidate_version_id"])
            entry["result"] = result
            if not result["can_continue"]:
                entry["stop"] = result["proof"]
                break
        else:
            records[-1]["stop"] = "ROUND_LIMIT"
        result = evaluate_candidate(wp04, store, policy, original, case, records)
        (out / f"{case['id']}.json").write_text(
            json.dumps(
                case | {"rounds": records, "evaluation": result},
                ensure_ascii=False,
                default=str,
                indent=2,
            ),
            encoding="utf8",
        )
