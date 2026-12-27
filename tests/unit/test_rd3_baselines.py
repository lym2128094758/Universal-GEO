import json

import pytest

from geo.experiments.rd3_baselines import instruction, parse


def test_binding_and_unavailable_sources():
    packet = {
        "edit_id": "a",
        "target_block_id": "b",
        "source_spans": [[2, 4]],
        "source_fact_ids": ["s"],
        "required_qualifiers": [],
    }
    for method in ("statistics", "citations", "authority"):
        with pytest.raises(ValueError):
            instruction(method, packet)
    assert "原文" in instruction("A3", packet)
    payload = packet | {
        "proposed_text": "示例",
        "claims_preserved": ["s"],
        "claims_added": [],
        "claims_removed": [],
        "risk_flags": [],
    }
    assert parse(json.dumps(payload), packet) == payload
    for change in (
        {"claims_added": ["x"]},
        {"target_block_id": "other"},
        {"source_spans": [[2, 5]]},
        {"claims_preserved": []},
    ):
        with pytest.raises(ValueError):
            parse(json.dumps(payload | change), packet)
    with pytest.raises(ValueError):
        parse('{"edit_id":"a",' + json.dumps(payload)[1:], packet)
