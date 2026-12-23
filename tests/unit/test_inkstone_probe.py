import json
from decimal import Decimal
from uuid import uuid4

import httpx
import pytest

from geo.infrastructure.llm.adapter import Capabilities, Model, ModelError
from geo.infrastructure.llm.inkstone import BASE_URL, PROVIDER
from geo.infrastructure.llm.openai_compat import OpenAICompatible
from scripts.geo_model_001b_probe import EXPECTED, MODEL, make_request, run


@pytest.mark.parametrize(
    ("model", "completion_tokens", "status"),
    [
        (MODEL, 8, "PENDING_CONSOLE_RECONCILIATION"),
        (None, 8, "RECONCILIATION_REQUIRED"),
        ("different-model", 8, "RECONCILIATION_REQUIRED"),
        (MODEL, 65, "RECONCILIATION_REQUIRED"),
    ],
)
def test_one_shot_probe(tmp_path, model, completion_tokens, status):
    calls = []

    def simulate(request):
        calls.append(request)
        assert str(request.url) == BASE_URL + "/chat/completions"
        assert (tmp_path / "reservation.json").is_file()
        assert json.loads(request.content)["max_tokens"] == 64
        return httpx.Response(
            200,
            json={
                "model": model,
                "choices": [
                    {"message": {"content": EXPECTED}, "finish_reason": "stop"}
                ],
                "usage": {
                    "prompt_tokens": 24,
                    "completion_tokens": completion_tokens,
                    "total_tokens": 24 + completion_tokens,
                },
            },
        )

    with httpx.Client(transport=httpx.MockTransport(simulate)) as client:
        adapter = OpenAICompatible(
            Model(
                provider=PROVIDER,
                name=MODEL,
                config_version="test",
                capabilities=Capabilities(max_context=2048, max_output=64),
            ),
            BASE_URL,
            "test-fixture-credential",
            client=client,
            require_reported_model=True,
        )
        request = make_request(uuid4(), uuid4())
        result = run(tmp_path, adapter, request)
        with pytest.raises(ModelError, match="ERR_PROBE_ALREADY_RESERVED"):
            run(tmp_path, adapter, request)
    assert len(calls) == 1
    assert result["status"] == status
    assert result["continuation_allowed"] is False
    assert Decimal(result["reserved_ink_points"]) == Decimal("2.304")
    if status == "PENDING_CONSOLE_RECONCILIATION":
        assert Decimal(result["usage_cost_upper_bound_ink_points"]) == Decimal("0.056")
        assert result["console_charge_ink_points"] is None
        assert result["expected_chinese_response"]
    assert "test-fixture-credential" not in (tmp_path / "receipt.json").read_text()
