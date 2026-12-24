"""Hostile and incomplete sample manifests plus an actual study export."""

import json
from copy import deepcopy

import pytest

from geo.build_lab.contracts import Experiment, default_config
from geo.build_lab.runner import run_experiment
from geo.build_lab.stats import aggregate
from geo.studio.lab2_design import Study, execute_study, freeze, prepare
from geo.studio.qc5 import audit_export, audit_result, quality


@pytest.fixture(scope="module")
def bundle():
    p = freeze(None, "local", {"preregister": True})
    result = execute_study(None, {"payload": p, "space": "local"}, lambda x: None)
    return json.loads(json.dumps({"registration": p, "result": result}))


def test_verifies_export_and_preserves_label_limits(bundle):
    out = audit_export(bundle, space="local")
    assert out["status"] == "MATCH" and out["manifest_checked"]
    assert out["audit"]["contrasts"]["B"]["p"] == 0.125
    assert out["audit"]["assigned_rows"] == 16
    assert out["quality"]["status"] == "REVIEW"
    assert {"QUERY_TEMPLATE", "CEILING", "FLOOR"} <= out["quality"]["counts"][
        "codes"
    ].keys()
    assert all(
        x["semantic_sufficiency"] == "NOT_REVIEWED" for x in out["quality"]["samples"]
    )
    assert audit_export(bundle)["status"] == "PARTIAL"
    assert "MANIFEST" in audit_export(bundle, space="other")["design_errors"]
    assert "河谷写作课" not in json.dumps(out, ensure_ascii=False)


def test_wrong_seed_or_scope_cannot_be_reused_as_a_matching_export(bundle):
    altered = deepcopy(bundle)
    altered["registration"]["config"]["seed"] += 1
    altered["result"]["production"] = True
    out = audit_export(altered, space="local")
    assert {"DESIGN_BINDING", "MANIFEST", "OFFLINE_SCOPE"} <= set(out["design_errors"])
    assert out["status"] == "MISMATCH"
    altered["registration"]["config"]["dataset"] = "project"
    with pytest.raises(PermissionError):
        audit_export(altered, space="local")


def test_quarantines_normalized_duplicates_and_future_peers():
    cfg = default_config()
    a, b = cfg["families"][:2]
    c = deepcopy(a)
    c.update(id="dup", article="\u200b" + a["article"])
    cfg["families"].append(c)
    a["competitors"]["later"] = b["article"]
    data = Experiment.model_validate(cfg)
    links = {
        a["id"]: {"date": "2026-01-02", "cohort": "early"},
        b["id"]: {"date": "2026-01-03", "cohort": "holdout"},
    }
    report = quality(data, links)
    assert report["status"] == "BLOCKED"
    assert {"DUPLICATE_FAMILY", "FUTURE_COMPETITOR", "SHARED_EVIDENCE_ID"} <= report[
        "counts"
    ]["codes"].keys()
    assert quality(data)["dataset_hash"] != report["dataset_hash"]
    assert (
        quality(data, policy={"near_jaccard": 0.85})["dataset_hash"]
        == quality(data)["dataset_hash"]
    )


def test_split_contamination_detects_changed_versions_and_unselected_sources():
    cfg = default_config()
    a, b, c = cfg["families"][:3]
    a["partition"] = "train"
    b["versions"] = {"A": a["article"] + "。"}
    c["co_versions"] = {"B": {"c2": "\u200b" + a["article"]}}
    report = quality(cfg)
    assert {"PARTITION_LEAK", "NEAR_PARTITION_LEAK"} <= report["counts"]["codes"].keys()
    assert report["status"] == "BLOCKED"


def test_missing_gold_is_unknown_and_answer_hint_is_not_automatic_evidence():
    cfg = default_config()
    f = cfg["families"][0]
    q = f["queries"][0]
    q["text"] = "个人版价格是８０元吗？"
    f["queries"] += [
        q | {"id": "same", "text": "个人版价格是80元吗？"},
        {
            "id": "absent",
            "text": "为何延迟？",
            "intent": "解释",
            "gold_source": "missing",
        },
    ]
    f["article"] += "个人版价格为80元。"
    report = quality(cfg)
    assert {
        "ANSWER_IN_QUERY",
        "MISSING_GOLD",
        "DUPLICATE_QUERY",
        "REDUNDANT_EVIDENCE",
    } <= report["counts"]["codes"].keys()
    missing = next(r for r in report["samples"] if r["query_id"] == "absent")
    assert missing["difficulty"] == "UNKNOWN" and missing["gold_count"] is None
    assert missing["lexical_overlap"] is None and missing["evidence_sentences"] is None
    assert report["extremes"] is None


def test_duplicate_replacing_missing_assignment_and_corrupt_metrics_are_all_reported(
    bundle,
):
    corrupt = deepcopy(bundle)
    rows = corrupt["result"]["rows"]
    rows[0] = rows[1]
    rows[2]["query_digest"] = "changed"
    rows[3]["evidence_coverage"] = float("nan")
    rows[4]["evidence_coverage"] = True
    corrupt["result"]["summary"]["contrasts"]["B"]["ci_95"] = [0, 0]
    out = audit_export(corrupt, space="local")
    assert out["status"] == "MISMATCH"
    codes = [e["code"] for e in out["audit"]["errors"]]
    assert {"MISSING_ROWS", "DUPLICATE_ROW", "ROW_BINDING", "SUMMARY_MISMATCH"} <= set(
        codes
    )
    assert codes.count("INVALID_OUTCOME") == 2
    assert out["quality"]["status"] == "BLOCKED"
    json.dumps(out, allow_nan=False)


def test_missing_values_unequal_cluster_size_and_holm(tmp_path):
    cfg = default_config()
    cfg["arms"].append({"id": "C", "budget": 32})
    cfg["families"][0]["queries"] = cfg["families"][0]["queries"][:1]
    r = run_experiment(cfg, tmp_path)
    for row in r["rows"]:
        if row["arm"] == "A":
            row["evidence_coverage"] = 0
        if row["arm"] == "B":
            row["evidence_coverage"] = int(row["family"] == "demo1")
        if row["arm"] == "C" and row["family"] == "demo1":
            row["evidence_coverage"] = None
    r["summary"] = aggregate(r["rows"], arms=list("ABC"))
    calculation = audit_result(cfg, r, "evidence_coverage")
    assert calculation["status"] == "MATCH"
    assert calculation["contrasts"]["C"]["n"] == 3
    assert calculation["arms"]["C"]["complete_mean"] is None
    assert calculation["contrasts"]["B"]["mean"] == 0.25
    assert calculation["contrasts"]["C"]["missing_pairs"] == 1
    r["summary"]["contrasts"]["C"]["holm"] = -1
    assert audit_result(cfg, r, "evidence_coverage")["status"] == "MISMATCH"


def test_protocol_primary_not_inferred_from_summary(bundle):
    exp, _ = prepare(None, "local", Study())
    result = deepcopy(bundle["result"])
    result["summary"]["metric"] = "target_rr"
    out = audit_result(exp, result, "evidence_coverage")
    assert {"code": "SUMMARY_MISMATCH", "field": "metric"} in out["errors"]
    with pytest.raises(ValueError):
        audit_result(exp, result, "not_registered")


def test_monte_carlo_reanalysis_uses_family_seed_and_row_order_is_irrelevant(tmp_path):
    cfg = default_config()
    target = cfg["families"][0]
    # Exercise the >16-unit inference branch, never a research or training dataset.
    for i in range(13):
        cfg["families"].append(
            target | {"id": f"test_{i}", "article": target["article"] + str(i)}
        )
    result = run_experiment(cfg, tmp_path)
    result["rows"].reverse()
    report = audit_result(cfg, result, "evidence_coverage")
    assert report["status"] == "MATCH" and not report["contrasts"]["B"]["exact"]


def test_tampering_with_visible_context_detected_even_if_published_statistics_match(
    bundle,
):
    edited = deepcopy(bundle)
    row = edited["result"]["rows"][0]
    row["context_hash"] = "changed"
    row["tokens"] += 1
    report = audit_export(edited, space="local")
    assert report["audit"]["status"] == "MATCH"
    assert report["status"] == "MISMATCH"
    assert set(report["traces"]["errors"][0]["fields"]) == {"tokens", "context_hash"}


def test_robust_to_broken_row_payloads(bundle):
    edited = deepcopy(bundle)
    edited["result"]["rows"][:3] = [{}, None, {"family": []}]
    report = audit_export(edited, space="local")
    assert report["quality"]["status"] == "BLOCKED"
    assert report["status"] == "MISMATCH"


def test_position_counterbalance_and_context_budget(tmp_path):
    from geo.studio.qc5 import audit_traces

    cfg = default_config()
    cfg["environment"] = "E2"
    for arm, method in zip(cfg["arms"], ("first", "overlap"), strict=True):
        arm["generation"] = method
    rows = run_experiment(cfg, tmp_path / "e2")["rows"]
    assert audit_traces(cfg, rows)["status"] == "MATCH"
    rows[0]["trials"][0]["order"].reverse()
    assert audit_traces(cfg, rows)["status"] == "MISMATCH"
    cfg["environment"] = "E3"
    cfg["arms"][0].update(budget=3, reranker="token_f1")
    rows = run_experiment(cfg, tmp_path / "e3")["rows"]
    assert audit_traces(cfg, rows)["status"] == "MATCH"
    rows[0]["retrieved"] = ["target/999"]
    assert audit_traces(cfg, rows)["status"] == "MISMATCH"
