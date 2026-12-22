import json
import os
from hashlib import sha256
from pathlib import Path

from test_geo_sem_shadow import _diagnose, _one
from test_wp11_plans import actor
from test_wp12_generation import enabled

from geo.benchmark.longform import dataset
from geo.experiments.query_relevance import overlap

_ = actor


def test_sem002_fair_same_downstream_and_candidate_pool(wp04, actor, monkeypatch):
    target = os.getenv("GEO_SEM002_FAIR")
    _, entries = dataset()
    ranks = {}
    if target:
        output = Path(target) / "01_SEM001公平对照复核"
        ranks = {
            record["key"]: record["rankings"]
            for line in (output / "固定候选双口径.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
            if (record := json.loads(line))
        }
        assert len(ranks) == 150
    project = wp04.project()
    enabled(wp04, project)
    wp04.client.app.state.wp12_semantic_mock_projects = (
        wp04.client.app.state.wp12_isolated_projects
    )
    headers = actor(project)
    report = []
    for entry in entries if target else entries[:1]:
        base, blocks = _diagnose(wp04, project, headers, entry)
        bodies = {
            str(b.block_index): b.original_text
            for b in blocks.values()
            if b.block_type == "PARAGRAPH" and b.original_text
        }
        hashes = {k: sha256(v.encode()).hexdigest() for k, v in bodies.items()}
        for index, question in enumerate(
            entry["queries"] if target else entry["queries"][:1]
        ):
            key = f"{entry['article_id']}-{index}"
            query = question["text"]
            methods = ranks.get(
                key,
                {
                    "R0_native": [
                        {"key": k, "score": float(s), "confidence": float(s)}
                        for k, text in bodies.items()
                        if (s := overlap(query, text))
                    ],
                    "R0_calibrated": [],
                },
            )
            local = {}
            for name, hits in methods.items():
                row = _one(
                    wp04,
                    headers,
                    base,
                    key,
                    query,
                    question["intent"],
                    blocks,
                    None,
                    name,
                    [
                        hit | {"text_sha256": hashes[hit["key"]]}
                        for hit in hits
                        if hit["key"] in hashes
                    ],
                    monkeypatch,
                )
                assert len(row["candidates"]) == 18
                local[name] = {
                    k: row[k]
                    for k in (
                        "selected",
                        "slots",
                        "action",
                        "solver",
                        "missing_fact_count",
                    )
                }
            report.append(
                {
                    "article_id": entry["article_id"],
                    "query_no": index,
                    "query": query,
                    "expected": question["expected"],
                    "candidates": len(bodies),
                    "methods": local,
                }
            )
    if target:
        assert len(report) == 150 and all(len(row["methods"]) == 10 for row in report)
        (output / "同口径实库规划1500组.jsonl").write_text(
            "".join(json.dumps(row, ensure_ascii=False) + "\n" for row in report),
            encoding="utf-8",
        )
