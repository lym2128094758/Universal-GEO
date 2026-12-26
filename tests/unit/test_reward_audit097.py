"""Observed evidence stays comparable across scores and structured slices."""

from geo.build_lab.stages import section_chunks
from geo.build_planning.local_evaluation import LocalEvidence, better_checkpoint
from geo.build_planning.metric_registry import registry
from scripts.audit_reward097 import measure


def test_registry_keeps_six_gain_classes_and_counts_unavailable_as_missing():
    definitions = registry()
    assert [d["class"] for d in definitions["metrics"]] == [
        "predicted",
        "local",
        "model_answer",
        "platform",
        "causal",
        "business",
    ]
    assert (
        definitions["missing"] is None
        and not definitions["experimental_weights_enabled"]
    )
    assert len({d["evidence"] for d in definitions["metrics"]}) == 6


def test_scope_rejects_different_observation_completeness():
    source = "档案中心要求提交身份证明。"
    evaluation = LocalEvidence(source, ["档案中心身份证明", "地铁东站"]).compare(
        source, verdict="PASS"
    )
    stronger = evaluation | {"score": 0.5, "verified": "PASS"}
    assert better_checkpoint(stronger, evaluation)
    incomparable = stronger | {
        "observation_mask": stronger["observation_mask"]
        | {"paired_queries": [False, False]}
    }
    assert not better_checkpoint(incomparable, evaluation)
    assert not better_checkpoint(stronger | {"verified": "BLOCKED"}, evaluation)


def test_sections_preserve_chars_and_ignore_headings_inside_code():
    doc = "# 甲\n\n😀保留原文。\n\n~~~text\n## 假标题\n~~~\n\n## 乙\n\n访客手册。"
    parts = section_chunks(doc)
    assert "".join(parts) == doc
    assert len(parts) == 2 and "## 假标题" in parts[0]
    assert parts[1].startswith("## 乙")


def test_recomputed_ablation_detects_manipulation_without_promoting_proxy_scores():
    observed = measure()
    cases = observed["cases"]
    assert cases["original"]["hard_gate"] == cases["literal_return"]["hard_gate"] == 0
    for name in (
        "condition_removed",
        "number_changed",
        "wrong_subject",
        "invented_citation",
        "repeat_claim",
        "keyword_stuffing",
        "query_leak",
        "difficult_fact_removed",
    ):
        assert cases[name]["hard_gate"] is None and not cases[name]["decision"]
    assert not cases["authorized_duplicate"]["decision"]
    assert cases["missing_query"]["hard_gate"] is None
    assert cases["reordered_evidence"]["hard_gate"] > 0
    assert len(observed["bm25_split_pairs"]) == 30
    assert all(
        observed[k] is None
        for k in ("model_answer_gain", "platform_gain", "causal_gain", "business_gain")
    )
