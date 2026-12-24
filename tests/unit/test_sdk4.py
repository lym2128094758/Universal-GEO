"""Research candidate checks against real DSL, route, and WP13 contracts."""

import json
from copy import deepcopy

import pytest

from geo.build_strategy import catalog
from geo.studio.sdk4 import (
    ExecutorRegistry,
    calibrate,
    compare_versions,
    inspect_candidate,
    replay,
)

RULE = {"field": "ctx.char_count", "op": "GE", "value": 10}
SPEC = {
    "parent": "STR_CORE_0001",
    "title": "问候移位研究",
    "rule": RULE,
    "operations": ["OP_01B"],
}
DOC = {
    "format": "markdown",
    "text": "# 图书馆\n\n大家好！\n\n"
    + "介绍内容供参考。" * 24
    + "\n\n## 说明\n\n开放时间为10天。",
    "frozen": [],
}


def kinds(result):
    return {x["kind"] for x in result["conflicts"]}


def test_real_composition_runs_on_copy_and_verifies_intermediate_changes():
    req = {**SPEC, "operations": ["OP_01B", "OP_02A"], "requires": ["STR_CORE_0002"]}
    previous = deepcopy((req, DOC))
    report = inspect_candidate(req, DOC, tenant="p")
    assert report["status"] == "QUARANTINE" and report["enabled"] is False
    assert report["order"] == ["OP_02A", "OP_01B"]
    assert report["edges"]["OP_01B"] == ["OP_02A"]
    assert report["eligible"] and len(report["similar"]) == 18
    sim = report["simulation"]
    first, last = sim["operations"]
    assert first["status"] == "DIAGNOSED" and not first["changed"]
    assert last["verdict"] == "PASS" and last["changed"]
    assert sim["output_sha256"] != sim["source_sha256"]
    assert not sim["publication"] and not sim["persisted"] and not sim["model_calls"]
    assert (req, DOC) == previous
    assert replay(req, DOC, "", json.loads(json.dumps(report)), tenant="p")["match"]
    for patch in (
        {"tenant": "q"},
        {"paused": ["STR_CORE_0002"]},
        {"scope": {"platform": "b"}},
    ):
        with pytest.raises(ValueError, match="指纹"):
            replay(req, DOC, "", report, **{"tenant": "p", **patch})
    with pytest.raises(ValueError, match="指纹"):
        replay({**req, "version": 2}, DOC, "", report, tenant="p")
    with pytest.raises(ValueError, match="指纹"):
        replay(req, {**DOC, "text": DOC["text"] + "。"}, "", report, tenant="p")


def test_pauses_scopes_frozen_text_and_missing_conditions_fail_closed():
    req = {**SPEC, "scope": {"industry": "文旅", "min_chars": 5}}
    assert not inspect_candidate(req, DOC)["eligible"]
    assert not inspect_candidate(
        req, DOC, scope={"industry": "文旅"}, paused=[SPEC["parent"]]
    )["eligible"]
    frozen = {**DOC, "frozen": [[0, len(DOC["text"])]]}
    results = inspect_candidate({**SPEC, "target": "大家好！"}, frozen)["simulation"]
    assert results["operations"][0]["reason"] == "FROZEN_RANGE"
    assert results["output_sha256"] == results["source_sha256"]
    unknown = {"field": "ctx.high_traffic", "op": "EQ", "value": False}
    results = inspect_candidate({**SPEC, "rule": unknown}, DOC)["simulation"]
    assert results["result"] == "UNKNOWN" and results["operations"] == []
    constrained = {**SPEC, "parent": "STR_CORE_0005", "operations": ["OP_05A"]}
    result = inspect_candidate(constrained, DOC)["simulation"]
    assert (
        result["operations"][0]["reason"] == "MODEL_UNAVAILABLE"
        and not result["changed"]
    )


def test_scoped_alias_binding_typed_parameters_counterexamples_and_version_changes():
    registry = ExecutorRegistry()
    registry.register("DISC_MOVE", "OP_01B", catalog()["version"])
    for alias, op, version in [
        ("OP_01B", "OP_01B", catalog()["version"]),
        ("DISC_NEW", "OP_01B", "stale"),
        ("DISC_MOVE", "OP_01B", catalog()["version"]),
    ]:
        with pytest.raises(ValueError):
            registry.register(alias, op, version)
    rule = {**RULE, "value": {"param": "size"}}
    req = {**SPEC, "rule": rule, "parameters": {"size": 10}}
    result = inspect_candidate(
        {**req, "operations": ["DISC_MOVE"]}, DOC, registry=registry
    )
    assert result["order"] == ["OP_01B"]
    assert {e["result"] for e in result["examples"]} == {"TRUE", "FALSE", "UNKNOWN"}
    assert any(e["counterexample"] for e in result["examples"])
    assert result["simulation"]["changed"]
    delta = compare_versions(req, {**req, "parameters": {"size": 40}, "version": 2})
    assert set(delta) == {"version", "parameters", "rule"}
    for params in ({"size": True}, {"other": 42}, {"size": 10, "unused": 0}):
        with pytest.raises(ValueError):
            inspect_candidate({**req, "parameters": params})
    with pytest.raises(ValueError):
        inspect_candidate({**req, "operations": ["DISC_MOVE"]})


def test_commutative_duplicates_and_conditions_are_not_conflated_with_or():
    high = {**RULE, "op": "LT", "value": 55}
    req = {**SPEC, "rule": {"op": "AND", "children": [RULE, high]}}
    peer = {**req, "title": "调序版本", "rule": {"op": "AND", "children": [high, RULE]}}
    result = inspect_candidate(req, peers=[peer])
    assert result["similar"][0]["score"] == 1 and "SEMANTIC_DUPLICATE" in kinds(result)
    group = [{**RULE, "op": "GT", "value": 9}, {**RULE, "op": "LT", "value": 10}]
    result = inspect_candidate({**SPEC, "rule": {"op": "AND", "children": group}})
    assert "CONDITION_CONFLICT" in kinds(result) and not result["eligible"]
    assert inspect_candidate({**SPEC, "rule": {"op": "OR", "children": group}})[
        "eligible"
    ]


def test_absent_prerequisites_cycles_overlaps_and_resource_contention():
    req = {
        **SPEC,
        "operations": ["OP_01B", "OP_01B", "OP_18A", "OP_01C"],
        "budget": 1,
        "target": "大家好！",
    }
    result = inspect_candidate(req, DOC)
    assert {
        "OPERATION_DUPLICATE",
        "TARGET_CONFLICT",
        "OPERATION_CONFLICT",
        "DEPENDENCY_CONFLICT",
        "RESOURCE_CONTENTION",
        "CROSS_COVERAGE",
    } <= kinds(result)
    assert not result["eligible"] and not result["simulation"]["operations"]
    cycle = {
        **SPEC,
        "operations": ["OP_01B", "OP_02A"],
        "after": {"OP_02A": ["OP_01B"], "OP_01B": ["OP_02A"]},
    }
    result = inspect_candidate(cycle, DOC)
    assert "ORDER_DEPENDENCY" in kinds(result) and not result["order"]
    missing = inspect_candidate(
        {**SPEC, "parent": "STR_CORE_0011", "operations": ["OP_11A"]}
    )
    assert "DEPENDENCY_CONFLICT" in kinds(missing)


def test_spoofed_or_disputed_knowledge_never_enters_candidate():
    target = "青松课程报名10。"
    doc = {**DOC, "text": DOC["text"] + "\n\n" + target}
    spec = {
        **SPEC,
        "parent": "STR_CORE_0006",
        "operations": ["OP_06A"],
        "target": target,
    }
    fact = {
        "tenant": "p",
        "kind": "numeric_spec",
        "subject": "青松",
        "value": "10人",
        "quote": "青松课程报名10人。",
        "authorized": True,
        "tier": "A",
        "active": True,
        "source_id": "a",
        "fact_id": "f",
    }
    assert (
        inspect_candidate({**spec, "facts": [fact]}, doc)["simulation"]["operations"][
            0
        ]["reason"]
        == "MISSING_AUTHORIZED_FACT"
    )
    for override in (
        {"tenant": "q"},
        {"authorized": False},
        {"version": "stale"},
        {"active": False},
    ):
        out = inspect_candidate(spec, doc, tenant="p", facts=[{**fact, **override}])
        assert out["simulation"]["operations"][0]["reason"] == "MISSING_AUTHORIZED_FACT"
    values = [fact, {**fact, "value": "10元", "fact_id": "b"}]
    out = inspect_candidate(spec, doc, tenant="p", facts=values)
    assert "FACT_SOURCE_CONFLICT" in kinds(out) and not out["simulation"]["changed"]
    assert not out["eligible"]
    good = inspect_candidate(spec, doc, tenant="p", facts=[fact])
    assert good["simulation"]["operations"][0]["fact_ids"] == ["f"]


def test_calibration_keeps_test_families_separate_and_preserves_unknowns():
    rows = [
        {
            "id": str(i),
            "value": i % 5,
            "success": i % 5 >= 3,
            "industry": "教育",
            "platform": "本地",
            "length": 600,
            "authorized": True,
            "split": "train" if i < 10 else "test",
        }
        for i in range(15)
    ]
    bad = [
        {**rows[0], "success": None},
        {**rows[1], "revoked": True},
        {**rows[2], "future": True},
    ]
    kwargs = {
        "fixed": 1,
        "industry": "教育",
        "platform": "本地",
        "length": 2000,
        "quantile": 0.5,
    }
    score = calibrate(rows + bad, **kwargs)
    assert score["eligible_n"] == 15 and sum(score["excluded"].values()) == 3
    methods = score["methods"]
    assert methods["fixed"]["threshold"] == 1 and methods["quantile"]["threshold"] == 2
    for method in ("feedback", "bayesian", "industry", "platform", "length"):
        assert methods[method] == {
            "n": 10,
            "test_n": 5,
            "threshold": 3,
            "balanced_accuracy": 1,
        }
    flipped = calibrate(
        [
            {**r, "success": not r["success"]} if r["split"] == "test" else r
            for r in rows
        ],
        **kwargs,
    )
    for key, item in methods.items():
        assert flipped["methods"][key]["threshold"] == item["threshold"]
    assert flipped["methods"]["feedback"]["balanced_accuracy"] == 0
    assert calibrate(rows[:1], fixed=2)["methods"]["feedback"]["threshold"] is None
    assert (
        calibrate(rows, fixed=2, industry="其他")["methods"]["industry"][
            "balanced_accuracy"
        ]
        is None
    )
    with pytest.raises(ValueError, match="文章族"):
        calibrate([{**r, "family": "same"} for r in rows], **kwargs)
    with pytest.raises(ValueError, match="重复"):
        calibrate(rows + rows, **kwargs)


def test_reviewed_cross_paragraph_condition_cannot_be_applied():
    doc = {**DOC, "text": DOC["text"].replace("开放时间为10天。", "仅限本人办理。")}
    sim = inspect_candidate(SPEC, doc)["simulation"]
    run = sim["operations"][0]
    assert run["verdict"] == "REVIEW_REQUIRED" and run["reason"] == "WP13"
    assert run["proposed_sha256"] != run["input_sha256"]
    assert sim["source_sha256"] == sim["output_sha256"] and not sim["changed"]
