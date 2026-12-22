import json
from uuid import uuid4

import pytest
from test_wp12_patch import _book, _slot

from geo.application.content_errors import ContentError
from geo.generation.executor import execute
from geo.generation.executor_registry import IMPLEMENTED
from geo.generation.fact_guard import verify_change
from geo.generation.programs import expand_brand, technical_ticket
from geo.infrastructure.llm.adapter import Model
from geo.infrastructure.llm.mock import MockLLMProviderAdapter


def test_registered_short_form_is_expanded_once_in_heading():
    before = "# YLD 维护说明"
    block = str(uuid4())
    edit, alias = expand_brand(block, before, ("YLD", "虚构云岭工装"))
    assert edit.new_text == "# 虚构云岭工装（YLD） 维护说明"
    assert (
        verify_change(before, edit.new_text, block, {}, [], known_alias=alias)["status"]
        == "EXACT_CLAUSE_GUARD_PASSED"
    )
    for no in [
        (before, None),
        ("# YLD设备", ("YLD", "虚构云岭工装")),
        ("# YLD 与 YLD", ("YLD", "虚构云岭工装")),
    ]:
        with pytest.raises(ContentError):
            expand_brand(block, *no)


def test_technical_advisories_never_emit_body_patch():
    archive = {
        "technical_operations": ["OP_16A", "OP_16B", "OP_16C", "OP_16D"],
        "disposition": "TECHNICAL_TICKET",
        "original_decision": {"reason": "OBSERVED_AX_BLOCKED"},
    }
    order = technical_ticket(archive)
    assert not order["body_modified"] and len(order["tasks"]) == 4
    assert all(task["status"] == "MANUAL_CHECK_REQUIRED" for task in order["tasks"])
    assert not any(spec.supports_production for spec in IMPLEMENTED.values())


@pytest.mark.parametrize(
    "operation_id,source,changed",
    [
        ("OP_01A", "段落 说明", "段落  说明"),
        ("OP_01C", "术语 说明", "术语  说明"),
        ("OP_09C", "# 资料 概述", "# 资料  概述"),
        ("OP_10A", "内容 说明", "内容  说明"),
    ],
)
def test_mock_interface_transport_requires_app_fixture(operation_id, source, changed):
    book = _book(source)
    target = next(iter(book.blocks))
    book.archive["plan"]["trace_id"] = str(uuid4())
    book.archive["scope"] = {"project_id": str(uuid4())}
    book.archive["disposition"] = "BOUNDED_SLOTS"
    book.archive["unbound"] = []
    book.archive["slots"] = [
        _slot(target)
        | {
            "operation_id": operation_id,
            "protected_entities": [],
            "allowed_fact_ids": [],
        }
    ]
    with pytest.raises(ContentError, match="app-owned fixture"):
        execute(book, {})

    def mock(archive, slot, local):
        assert local == {target: source}
        assert slot["operation_id"] == operation_id
        return MockLLMProviderAdapter(
            Model(
                provider="mock",
                name="interface-fixture",
                config_version="v1",
                is_mock=True,
            ),
            [
                json.dumps(
                    {
                        "plan_id": archive["plan"]["plan_id"],
                        "edits": [
                            {
                                "block_id": target,
                                "action": "replace",
                                "new_text": changed,
                            }
                        ],
                        "cited_fact_ids": [],
                        "self_check_frozen_intact": True,
                    }
                )
            ],
        )

    output, receipt = execute(book, {}, mock)
    assert output.decode() == changed and receipt["is_mock"]
    assert receipt["result"]["api_cost_cny"] == 0
    assert receipt["patches"][0]["operation_id"] == operation_id
