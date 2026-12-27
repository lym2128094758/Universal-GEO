import inspect

from geo.build_verify.nli import OfflineNLI
from geo.build_verify.semantic_edit import fresh_prose
from scripts.rd2_evaluate271 import outcome, paired_interval
from scripts.rd2_granularity263 import scopes
from scripts.rd2_model251 import evaluate


def test_isolate_default_nli_and_preserve_quantity_gate():
    assert inspect.signature(OfflineNLI).parameters["batch_size"].default == 1
    before = "由一個滑塊固定"
    after = "由滑塊固定"
    assert (
        fresh_prose(before, after, after, 0, len(before), independent_nli=object())[
            "status"
        ]
        == "BLOCKED"
    )


def test_nested_contexts_are_bound_to_the_original_named_section():
    text = "## 上架\n\n先入库。乙仓有两件。\n\n其他说明。\n\n## 后续\n\n无关。"
    a = text.index("先")
    task = {
        "question": "“上架”一节介绍什么？",
        "span": [a, text.index("。\n") + 1],
        "clause": [4, 9],
    }
    rows = list(scopes(text, task, "乙仓有三件"))
    assert rows[0][1] == "乙仓有两件"
    assert rows[1][2] == "乙仓有三件。"
    assert "其他说明" in rows[3][1] and "无关" not in rows[3][1]


def test_single_passage_endpoint_does_not_join_scattered_references():
    scores = outcome("车站开放。\n\n只有白天接待。", "车站", "车站开放。只有白天接待。")
    assert scores["paragraph/256"]["visible"] == 0
    assert scores["fixed/256"]["visible"] == 1
    assert paired_interval([]) == [None, None]


def test_closed_model_contract_does_not_accept_added_keys_or_deleted_number():
    task = {"arm": "A4", "span": [0, 5], "question": "数量"}
    assert (
        evaluate(task, "数量8个。", '{"replacement":"数量9个。"}', None)["status"]
        == "LOCK_CHANGED"
    )
    assert (
        evaluate(task, "数量8个。", '{"replacement":"原文","added":true}', None)[
            "status"
        ]
        == "CONTRACT_REJECT"
    )
