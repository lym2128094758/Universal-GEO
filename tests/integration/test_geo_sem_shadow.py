import json
import os
from hashlib import sha256
from pathlib import Path
from uuid import UUID

from test_article_diagnosis import _import
from test_r4a_semantic import decide
from test_wp11_plans import actor, build
from test_wp12_generation import enabled

from geo.benchmark.longform import dataset
from geo.decision import scheme_zero
from geo.document_processing.ir import parse_document
from geo.experiments.query_relevance import Hit, overlap_terms
from geo.experiments.semantic_shadow import shadow_targets

_ = actor


def _diagnose(wp04, project, headers, entry):
    key = entry["article_id"]
    article = _import(wp04, project, key, entry["article"])
    revision = article["version_id"]
    scope = {"project_id": project["project_id"], "article_version_id": revision}
    config = {"parser_version": "wp08-ir-3"}
    ir = parse_document(
        entry["article"].encode(),
        "markdown",
        version_id=UUID(revision),
        tenant_id=wp04.tenants[0],
        source_uri="fixture:geo-sem",
        parser_version="wp08-ir-3",
    )
    blocks = {str(b.block_id): b for b in ir.blocks}
    if entry.get("situation") == "保持原文":
        end = -1
        config["freezes"] = []
        for b in sorted(
            (
                b
                for b in ir.blocks
                if b.content_sha256 and b.source_byte_start is not None
            ),
            key=lambda b: (b.source_byte_start, -b.source_byte_end),
        ):
            if b.source_byte_start >= end:
                config["freezes"].append(
                    {
                        "block_index": b.block_index,
                        "original_sha256": b.content_sha256,
                        "reason": "fixture full protection",
                    }
                )
                end = b.source_byte_end
    response = wp04.client.post(
        f"/articles/{article['source_article_id']}/diagnose",
        json=scope | {"diagnosis_config": config},
        headers=headers(key + "-diagnose"),
    )
    assert response.status_code == 200, response.json()
    return scope | {
        "feature_snapshot_id": response.json()["diagnosis_id"],
        "optimization_mode": "SOURCE_SEMANTIC",
    }, blocks


def _one(
    wp04,
    headers,
    base,
    key,
    query,
    intent,
    blocks,
    historical,
    method,
    ranking,
    monkeypatch,
):
    traces = []
    original = scheme_zero.inspect_targets

    def observe(candidate, eligible_blocks, requested, source_chars, policy):
        if ranking is None:
            outcome = original(
                candidate, eligible_blocks, requested, source_chars, policy
            )
        else:
            ids = {hit["key"]: hit["text_sha256"] for hit in ranking}
            hits = [Hit(row["key"], row["score"], row["confidence"]) for row in ranking]
            outcome = shadow_targets(
                candidate, eligible_blocks, source_chars, policy, hits, ids
            )
        traces.append(
            {
                "strategy_id": candidate.strategy_id,
                "reasons": outcome.reasons,
                "counters": outcome.counts,
                "candidate_blocks": [
                    {
                        "block_index": blocks[block_id].block_index,
                        "sha256": sha256(body.encode()).hexdigest(),
                        "frozen": frozen,
                        "overlap": terms,
                        "lexical_score": len(terms),
                    }
                    for block_id, body, frozen in eligible_blocks
                    if block_id in blocks and (terms := overlap_terms(query, body))
                ]
                if method == "R0"
                else [],
                "chosen_block_index": (
                    blocks[outcome.match[1]].block_index
                    if outcome.match and outcome.match[1] in blocks
                    else None
                ),
                "selection_score": outcome.match[0] if outcome.match else None,
            }
        )
        return outcome

    with monkeypatch.context() as m:
        m.setattr(scheme_zero, "inspect_targets", observe)
        decision = decide(wp04, headers, base, key + "-" + method, query, intent)
        plan = build(wp04, decision, key + "-" + method + "-plan")
    assert plan.status_code in (200, 201), plan.json()
    row = {
        "method": method,
        "action": decision["action"],
        "selected": decision["selected_strategies"],
        "slots": len(plan.json()["slots"]),
        "solver": decision["solver_status"],
        "missing_fact_count": len(decision["missing_fact_requests"]),
        "candidates": [
            {
                "strategy": c["strategy_id"],
                "eligible": c["planning_eligible"],
                "state": c["lifecycle"],
                "rejections": c["rejection_reasons"],
                "target_block_indices": [
                    blocks[k].block_index
                    for k in c.get("target_block_ids", [])
                    if k in blocks
                ],
            }
            for c in decision["candidate_strategy_pool"]
        ],
        "traces": traces,
    }
    if historical and method == "R0":
        assert (row["action"], row["selected"], row["slots"]) == (
            historical["action"],
            historical["selected"],
            historical["slots"],
        )
    return row


def test_shadow_replay_keeps_existing_entrypoints(wp04, actor, monkeypatch):
    output = os.getenv("GEO_SEM_SHADOW_OUTPUT")
    root = Path(output) if output else None
    _, entries = dataset()
    inputs = {}
    if root:
        for line in (
            (root / "09_150组策略影子回放/目标排名.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
        ):
            row = json.loads(line)
            inputs[row["key"]] = row
        assert len(inputs) == 150
    project = wp04.project()
    enabled(wp04, project)
    wp04.client.app.state.wp12_semantic_mock_projects = (
        wp04.client.app.state.wp12_isolated_projects
    )
    headers = actor(project)
    results = []
    selected_entries = entries if root else entries[:1]
    if os.getenv("GEO_SEM_CASE_ONLY"):
        selected_entries = []
    for entry in selected_entries:
        base, blocks = _diagnose(wp04, project, headers, entry)
        for idx, q in enumerate(entry["queries"] if root else entry["queries"][:1]):
            key = f"{entry['article_id']}-{idx}"
            stored = inputs.get(key, {})
            results.append(
                {
                    "key": key,
                    "query": q["text"],
                    "expectation": q["expected"],
                    "situation": entry["situation"],
                    "methods": [
                        _one(
                            wp04,
                            headers,
                            base,
                            key,
                            q["text"],
                            q["intent"],
                            blocks,
                            stored.get("prior"),
                            method,
                            ranking,
                            monkeypatch,
                        )
                        for method, ranking in (
                            {"R0": None} | stored.get("rankings", {}) | {"R0": None}
                        ).items()
                    ],
                }
            )
    if root and (source := os.getenv("GEO_SEM_CASE_SOURCE")):
        _case_replay(wp04, headers, project, root, Path(source), monkeypatch)
    if root and results:
        file = root / "09_150组策略影子回放/实库规划回放.jsonl"
        file.write_text(
            "".join(json.dumps(x, ensure_ascii=False) + "\n" for x in results),
            encoding="utf-8",
        )


def _case_replay(wp04, headers, project, root, source, monkeypatch):
    doc = source.read_bytes()
    base, blocks = _diagnose(
        wp04,
        project,
        headers,
        {"article_id": "CASE-001-SEM", "article": doc.decode("utf-8-sig")},
    )
    expected = json.loads(
        (root / "10_真实文章五问对照/仅块编号与评分.json").read_text(encoding="utf-8")
    )
    queries = [
        ("2028考研应该什么时候开始准备？", "information"),
        ("北京新东方考研全年集训营怎么样？", "information"),
        ("北京新东方考研集训营适合哪些学生？", "definition"),
        ("考研全年集训营有哪些课程和服务？", "definition"),
        ("考研集训营和自己备考有什么区别？", "comparison"),
    ]
    output = []
    digests = {
        str(b.block_index): sha256(b.original_text.encode()).hexdigest()
        for b in blocks.values()
        if b.original_text is not None
    }
    for row, (query, intent) in zip(expected, queries, strict=True):
        assert row["source_sha256"] == sha256(doc).hexdigest()
        rankings = {
            method: [
                hit | {"text_sha256": digests[hit["key"]]}
                for hit in hits
                if method != "R4" or hit["key"] in row["r4_admitted"]
            ]
            for method, hits in row["ranking"].items()
            if method != "R0"
        }
        output.append(
            {
                "query_id": row["query_id"],
                "intent_source": "CALLER_COMPARISON_INTENT",
                "methods": [
                    _one(
                        wp04,
                        headers,
                        base,
                        row["query_id"] + "-CASE",
                        query,
                        intent,
                        blocks,
                        None,
                        method,
                        ranking,
                        monkeypatch,
                    )
                    for method, ranking in ({"R0": None} | rankings).items()
                ],
            }
        )
    destination = root / "10_真实文章五问对照/候选及门禁_仅块编号.json"
    destination.write_text(
        json.dumps(output, ensure_ascii=False, indent=2), encoding="utf-8"
    )
