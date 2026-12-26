"""One domain-specific positive, failure and boundary path for each frozen operation."""

import json
from uuid import UUID

import pytest

from geo.build_strategy import (
    adapt_response,
    catalog,
    execute,
    fingerprint,
    model_request,
    preview,
)
from geo.infrastructure.llm.adapter import LLMResponse, Usage

INVENTORY = {item["operation_id"]: item for item in catalog()["operations"]}
TENANT = str(UUID(int=123))
BASE = "背景记录。资料按流程整理，每一项由记录员留存备查。" * 42
QUERY = "青松课程内容是什么？"


def example(key):
    code = key[3:]
    op = INVENTORY[key]
    target, value, subject = "青松课程概况。", "青松课程覆盖三类操作。", "青松"
    before = "# 课程说明"
    after = BASE
    signals = {"unique_entity": True}
    extras = {}
    question = None
    query = ""
    if code == "01A":
        after += "\n\n结论：青松课程面向学员。"
    if code == "01B":
        target = "大家好！"
        after += "\n\n## 示范\n\n实例内容。"
    if code in ("01C", "10A", "10B", "10C"):
        before = "# 青松"
        target = {
            "10A": "该系统面向学员。",
            "10C": "上述设备已启用。",
            "10B": "已启用。",
            "01C": "面向学员。",
        }[code]
        value = subject
    if code in ("02A", "02B", "02C"):
        after += "\n\n## 说明\n\n课程仅限成年人。"
        extras["points"] = ["课程仅限成年人。"]
        if code == "02C":
            target = "摘要：内容如下。"
    if code == "02D":
        target = "摘要：青松课程介绍。"
        value = "2026年新学员"
    if code in ("03A", "03B", "03C", "12A", "12B", "12C"):
        question = query = QUERY
        extras["subqueries"] = [
            {"query": query, "score": 0.1},
            {"query": "其他", "score": 0.9},
        ]
        if code == "03B":
            before += "\n\n" + BASE
            after = ""
        if code == "03C":
            target = f"问：{query}\n答：非常好。"
    if code == "04A":
        target = "青松10人，金杉20人。"
        value = "10人"
    if code in ("04B", "07A", "04C", "04D"):
        target = "| 对象 | 人数 |\n| --- | --- |\n| 青松 | 10人 |\n| ↑ | 20人 |"
        if code in ("04B", "07A"):
            subject = "人数"
            value = "人" if code == "04B" else "2026年"
        if code == "04C":
            target = target.replace("↑", "金杉")
            value = "青松人数为10人，仅限白天，来源：文档甲。"
    if code in ("05A", "05B"):
        value = "青松是一种树木。"
        if code == "05B":
            target = "青松像一把伞。"
    if code in ("05C", "09B", "15A", "15B", "15E", "15C", "15D"):
        target = "GFM规范概况。"
        subject = "GFM"
        value = "扩展标记语言"
        signals["trademark"] = False
    if code in ("06A", "06B", "06C"):
        target = "青松课程报名10。"
        value = "10人"
        if code == "06B":
            target = "青松课程报名10人。"
            value = "仅限白天"
        if code == "06C":
            target = "青松课程增长10%。"
            value = "由20%变为30%，相差10个百分点"
    if code == "07B":
        value = "2026-10"
    if code == "07C":
        target = "青松今年开放。"
        value = "2026年"
    if code in ("08A", "08B", "08C"):
        value = "文档甲，课程简章，2026年"
        if code == "08A":
            after += "\n\n" + value
    if code in ("09A", "09C", "09D"):
        value = "青松课程中心" if code == "09A" else "院校信息"
        after += "\n\n院校信息。"
        if code == "09C":
            query = value
        if code != "09D":
            target = "## 青松"
    if code == "09E":
        extras["term"] = "资料"
    if code == "11A":
        target = "#### 费用"
    if code in ("11B", "11C"):
        query = "报名要求"
        if code == "11B":
            target = "## 说明"
        after += "\n\n报名要求见附录。"
    if code in ("13B", "13D", "17A", "17B"):
        value = "青松课程共10人。"
        if code in ("13D", "17A", "17B"):
            target = "青松课程共11人。"
        if code == "17A":
            signals["conflict"] = "SUPERSEDED"
    if code in ("14A", "14B", "14C"):
        before += "\n\n报名要求见附录。"
        value = "青松课程仅限白天。"
    if code.startswith("16"):
        signals.update(public_snapshot=True, private=False)
        signals[
            {
                "16A": "http_error",
                "16B": "robots_blocked",
                "16C": "render_gap",
                "16D": "missing_semantic_tags",
            }[code]
        ] = True
    if code == "17C":
        signals["conflict"] = "DISPUTED"
    if code == "18B":
        signals.update(high_traffic=True, high_citation=True, fact_clear=True)
    if code == "18C":
        signals.update(optimal_utility=0, mandatory_blocker=False, reasons=["ZERO_NET"])
    text = before + "\n\n" + target + "\n\n" + after
    payload = {
        "tenant": TENANT,
        "text": text,
        "version": fingerprint(text),
        "target": target,
        "query": query,
        "frozen": [],
        "completed": op["predecessors"].copy(),
        "signals": signals,
        **extras,
    }
    if op["fact_type"]:
        fact = {
            "subject": subject,
            "value": value,
            "fact_id": "a",
            "source_id": "文档甲",
            "kind": op["fact_type"],
            "version": payload["version"],
            "tenant": TENANT,
            "authorized": True,
            "active": True,
            "tier": "A",
            "question": question,
            "exclusive": True,
            "redacted": True,
        }
        if code in ("04C", "06B"):
            fact["condition"] = "仅限白天"
        if code == "04C":
            fact["quote"] = value
        if code == "06C":
            fact.update(baseline=20, post=30)
        payload["facts"] = [fact]
        if code in ("04A", "12C"):
            other = (
                {"subject": "金杉", "value": "20人"}
                if code == "04A"
                else {"value": "青松课程包含绘图。"}
            )
            payload["facts"].append({**fact, **other, "fact_id": "b"})
    if op["route"] == "CONSTRAINED":
        request = model_request(key, payload, trace_id=UUID(int=12))
        payload["response"] = json.dumps(
            json.loads(request.messages[1].content)["option"]
        )
        payload["source"] = "SYNTHETIC"
    return payload


def test_catalog_is_complete_and_detached():
    matrix = catalog()
    assert len(INVENTORY) == 62 and len(matrix["strategies"]) == 18
    assert (
        len({INVENTORY["OP_" + s]["compatibility_id"] for s in ("05C", "09B", "15B")})
        == 1
    )
    assert all(
        row["operation_id"] in INVENTORY
        and row["compute_cost"]
        and row["required_fact_source"]
        for row in matrix["operations"]
    )
    matrix["strategies"][0]["operation_ids"].clear()
    assert catalog()["strategies"][0]["operation_ids"]


def test_catalog_operations_with_synthetic_evidence():
    for key, op in INVENTORY.items():
        p = example(key)
        result = execute(key, p)
        assert result["status"] != "BLOCKED", (key, result["reason"])
        assert result["publish"] == "HOLD_PUBLISH"
        assert result["changed"] == (
            op["route"] in {"MOVE", "CONSTRAINED", "DETERMINISTIC", "SUPPLEMENT"}
        ), key
        if result["changed"]:
            assert result["details"]["version"] == fingerprint(result["text"])
            lock = p["text"].index(p["target"])
            assert (
                execute(key, {**p, "frozen": [[lock, lock + 1]]})["reason"]
                == "FROZEN_RANGE"
            ), key
        else:
            assert result["text"] == p["text"]
        if op["fact_type"]:
            wrong_project = [{**row, "tenant": "different"} for row in p["facts"]]
            assert (
                execute(key, {**p, "facts": wrong_project})["reason"]
                == "MISSING_AUTHORIZED_FACT"
            ), key
        if op["route"] == "CONSTRAINED":
            assert execute(key, {**p, "response": "{}"})["reason"] == "UNSAFE_OUTPUT"
            assert (
                execute(key, {**p, "response": None})["reason"] == "MODEL_UNAVAILABLE"
            )
        if op["predecessors"]:
            assert (
                execute(key, {**p, "completed": []})["reason"] == "MISSING_PREDECESSOR"
            )
        assert (
            execute(key, {**p, "text": p["text"] + " "})["reason"] == "DOCUMENT_CHANGED"
        )
        assert (
            execute(key, {**p, "frozen": [[0, len(p["text"]) + 1]]})["reason"]
            == "UNRESOLVED_RANGE"
        )


def test_move_preserves_unique_paragraph_and_frozen_offsets():
    p = example("OP_01A")
    t = p["text"].replace("\n", "\r\n")
    i = t.index("资料")
    result = preview(t, "青松课程", [[i, i + 2]])
    assert result["changed"] and result["text"].count("结论：") == 1
    assert len(t) == len(result["text"])
    a, b = result["details"]["frozen"][0]
    assert result["text"][a:b] == "资料"
    assert not preview(result["text"])["changed"]
    assert not preview(t + "\n\n仅适用于周末。")["changed"]
    assert not preview(t + "\n\n结论：青松课程面向学员。")["changed"]
    assert preview(t, "青松课程怎样补办？")["reason"] == "QUERY_MISMATCH"
    assert preview(t, "", [[t.index("结论"), len(t)]])["reason"] == "FROZEN_RANGE"


def test_guards_for_table_qa_noop_summary_and_edits():
    p = example("OP_04A")
    p["facts"][0]["value"], p["facts"][1]["value"] = "20人", "10人"
    assert execute("OP_04A", p)["reason"] == "SUBJECT_VALUE_SWAP"
    p = example("OP_03B")
    p["facts"][0]["question"] = "青松课程说明？"
    assert execute("OP_03B", p)["reason"] == "QA_MISMATCH"
    p = example("OP_02B")
    p["text"] += "\n\n摘要：原始信息。"
    p["version"] = fingerprint(p["text"])
    assert execute("OP_02B", p)["reason"] == "ALREADY_SUMMARIZED"
    p = example("OP_11A")
    s = p["text"].index(p["target"])
    assert execute("OP_11A", {**p, "edited": [[s, s + 2]]})["reason"] == "FROZEN_RANGE"
    assert execute("OP_11A", {**p, "completed": ["OP_18A"]})["reason"] == "CONFLICT"
    p["text"] += "\n\n" + p["target"]
    p["version"] = fingerprint(p["text"])
    assert execute("OP_11A", p)["reason"] == "AMBIGUOUS_TARGET"
    assert execute("OP_11A", {**p, "start": s})["changed"]
    p = example("OP_16B")
    p["signals"]["private"] = True
    assert execute("OP_16B", p)["reason"] == "PUBLIC_SNAPSHOT_REQUIRED"
    p = example("OP_18A")
    assert (
        execute("OP_18A", {**p, "signals": {"revoked": True}})["publish"]
        == "HOLD_PUBLISH"
    )


def test_wp07_adapter_fails_closed():
    p = example("OP_02B")
    req = model_request("OP_02B", p, trace_id=UUID(int=42))
    response = LLMResponse(
        text=p["response"],
        provider="test",
        requested_model="fixture",
        model="fixture",
        model_config_version="v1",
        prompt_template_version=req.prompt_template_version,
        usage=Usage(source="mock"),
        finish_reason="stop",
        latency_ms=1,
        trace_id=req.trace_id,
        is_mock=True,
    )
    assert adapt_response(req, response)["source"] == "SYNTHETIC"
    for update in (
        {"finish_reason": "length"},
        {"text": "{}"},
        {"text": '{"a":1,"a":2}'},
        {"trace_id": UUID(int=43)},
    ):
        with pytest.raises(ValueError):
            adapt_response(req, response.model_copy(update=update))
