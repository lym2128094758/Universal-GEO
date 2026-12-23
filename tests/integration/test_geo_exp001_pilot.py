import json
import os
from pathlib import Path
from statistics import mean
from time import perf_counter
from uuid import UUID, uuid4, uuid5

from sqlalchemy import text
from test_geo_exp001_db import approve, configure, import_versions

from geo.experiments.assignment import CELLS
from geo.experiments.exp_statistics import factorial
from geo.experiments.local_pilot_retrieval import LocalIndex, candidates, observe
from geo.experiments.pilot001 import fixtures
from geo.experiments.provenance import digest
from geo.experiments.registration import Observation
from geo.experiments.runner import session
from geo.infrastructure.db.repos import research_runs as ledger
from geo.infrastructure.llm.local_models import LocalOnnxEmbedding
from geo.verification.fact_gate import compare


def write(root, name, value):
    file = root / name
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_text(
        json.dumps(value, ensure_ascii=False, default=str, indent=2) + "\n",
        encoding="utf-8",
    )


def test_pilot001_a_real_paired_retrieval(wp04):
    root_value = os.getenv("GEO_EXP001_OUTPUT")
    output = Path(root_value) if root_value else None
    families = fixtures()
    full = digest(families)
    frozen = json.loads(
        Path("configs/benchmark/pilot001_a_v1.lock.json").read_text(encoding="utf-8")
    )
    assert full == frozen["artifact_hash_words"].replace(" ", "")
    assert len(families) == 20 and sum(len(r["queries"]) for r in families) == 40
    competitors = families
    if not output:
        families = families[:1]
    project = wp04.project()
    run = ledger.RunScope(wp04.tenants[0], UUID(project["project_id"]), uuid4())
    family_book = {}
    versions = {}
    for row in families:
        key, variant = import_versions(
            wp04,
            project,
            row["title"],
            {cell: v["content"] for cell, v in row["versions"].items()},
        )
        family_book[row["family"]] = key
        versions[key] = variant
        receipt = wp04.client.get(
            f"/article-versions/{variant['G11']}/integrity", headers=wp04.headers()
        )
        assert receipt.status_code == 200 and len(receipt.json()["chain"]) == 4
    runtime = Path(os.environ["GEO_EXP001_BGE"]) if output else None
    protocols = configure(
        run,
        {family_book[row["family"]]: row["industry"] for row in families},
        versions,
        {
            q["id"]: family_book[row["family"]]
            for row in families
            for q in row["queries"]
        },
        "E3" if output else "E0",
        "OFFLINE_LOCAL",
        manifest_hash=full,
        model_version=runtime.name if runtime else None,
    )
    clock = perf_counter()
    with session(wp04.db, run) as db:
        approve(db, run, protocols)
        assignment = {
            (r.family_id, r.arm_id): (r.assignment_id, r.article_version_id)
            for r in db.execute(
                text(
                    "SELECT family_id,arm_id,assignment_id,article_version_id FROM geo_core.exp_assignments"
                )
            )
        }
        index = None
        if runtime is not None:
            provider = LocalOnnxEmbedding(
                runtime / "model_quantized.onnx",
                runtime / "tokenizer.json",
                provider_version=runtime.name,
            )
            payload = {q["text"] for row in families for q in row["queries"]}
            for row in families:
                for arm in CELLS:
                    docs, chunks, _ = candidates(competitors, row, arm)
                    payload.update(docs.values())
                    payload.update(chunks.values())
            index = LocalIndex(db, provider, payload)
        indexed = perf_counter() - clock
        results = []
        for row in families:
            family = family_book[row["family"]]
            for q in row["queries"]:
                pairs = []
                for cell in CELLS:
                    sample = observe(competitors, row, q, cell, index)
                    key, version = assignment[family, cell]
                    details = sample["stages"]["article"]["metrics"]
                    chosen = details["rrf" if index else "bm25"]
                    observed = Observation(
                        assignment_id=key,
                        article_version_id=version,
                        query_id=q["id"],
                        repeat_index=0,
                        state="OBSERVED"
                        if chosen["state"] == "MEASURED"
                        else "UNKNOWN",
                        metrics={
                            f"article.{metric}": value
                            for metric, value in chosen.items()
                            if isinstance(value, float)
                        },
                        artifact_hash=digest(sample),
                    )
                    ledger.record(
                        db, run, observed, request_id=uuid5(key, q["id"]), attempt=1
                    )
                    pairs.append(sample)
                assert len({x["fixed_competitor_hash"] for x in pairs}) == 1
                results.extend(pairs)
        report = ledger.settle(db, run, actor="independent-reviewer")
        assert report == ledger.settle(db, run, actor="independent-reviewer")
        assert report["expected"] == len(results) == 8 * len(families)
    if output:
        write(
            output,
            "10_Pilot001_A完整数据集/冻结语料.json",
            {
                "hash": full,
                "source": "SYNTHETIC_AUTHORED_CHALLENGE_REUSE",
                "families": families,
            },
        )
        write(
            output,
            "11_原文与各实验版本全文/版本.json",
            {row["family"]: row["versions"] for row in families},
        )
        write(
            output,
            "09_E3真实本地检索实验/实库回放.json",
            {
                "protocol": protocols.model_dump(mode="json"),
                "report": report,
                "vector_index_sha256": index.snapshot,
                "version_lineage": "WP04+P0_REAL",
                "generation": "NOT_RUN",
            },
        )
        write(output, "12_逐查询逐版本实验结果/真实检索.json", results)
        safeguards = []
        for row in families:
            for cell in CELLS:
                before = row["versions"]["G00"]["content"]
                after = row["versions"][cell]["content"]
                findings = compare(before, after, row["family"])
                safeguards.append(
                    {
                        "family": row["family"],
                        "arm": cell,
                        "wp13_fact_gate_component": [x.code for x in findings],
                        "M12_external_truth": "UNKNOWN",
                        "literal_content_preserved": "".join(before.split())
                        == "".join(after.split()),
                        "origin": row["versions"][cell]["provenance"],
                    }
                )
        write(output, "07_指标注册表及计算验证/E1事实保真.json", safeguards)
        data = {}
        for row in families:
            body = [r for r in results if r["family"] == row["family"]]
            cells = {}
            for cell in CELLS:
                values = [
                    r["stages"]["article"]["metrics"]["rrf"]["recall@1"]
                    for r in body
                    if r["arm"] == cell
                    and r["stages"]["article"]["metrics"]["rrf"]["state"] == "MEASURED"
                ]
                if values:
                    cells[cell] = mean(values)
            if set(cells) == set(CELLS):
                data[family_book[row["family"]]] = cells
        write(
            output,
            "13_统计分析与功效模拟/Pilot析因描述.json",
            {
                "profile": "DETERMINISTIC_WITHIN_FAMILY_NO_CAUSAL_RANDOMIZATION_P_VALUE",
                "descriptive": factorial(data, seed=42),
                "unmeasured_families": len(families) - len(data),
            },
        )
        write(
            output,
            "16_资源消耗与性能/真实本地.json",
            {
                "index_build_and_approval_seconds": indexed,
                "total_seconds": perf_counter() - clock,
                "vector_count": len(payload),
                "vectors_bytes_uncompressed_halfvec_approx": len(payload) * 2056,
                "runtime": runtime.name,
                "2GiB": "NEEDS_ENVIRONMENT_TEST",
            },
        )
