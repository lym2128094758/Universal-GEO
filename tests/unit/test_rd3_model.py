import json

import pytest

from geo.experiments.rd3_baselines import FIELDS
from scripts.rd3_model337 import verify_reply


def test_untrusted_model_contract():
    text = "核验范围内的材料"
    packet = dict(
        zip(
            FIELDS,
            ["x", 1, [[0, len(text.encode())]], ["id"], [], text, ["id"], [], [], []],
            strict=True,
        )
    )
    packet.update(source=text, question="内容？")
    out = {k: packet[k] for k in FIELDS}
    assert verify_reply(text, packet, json.dumps(out), None)["status"] == "UNCHANGED"
    assert (
        verify_reply(text, packet, json.dumps({"结构": out}), None)["status"]
        == "CONTRACT_REJECT"
    )
    with pytest.raises(ValueError):
        verify_reply("旧版本", packet, json.dumps(out), None)
    out["claims_added"] = ["未授权"]
    assert (
        verify_reply(text, packet, json.dumps(out), None)["status"] == "CONTRACT_REJECT"
    )
