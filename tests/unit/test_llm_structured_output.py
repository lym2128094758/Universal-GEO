from types import SimpleNamespace
from typing import Literal
from uuid import uuid4

import pytest
from pydantic import BaseModel

from geo.infrastructure.llm.adapter import LLMRequest, Message, Model, ModelError
from geo.infrastructure.llm.mock import MockLLMProviderAdapter
from geo.infrastructure.llm.router import Binding, ModelGateway, Router


class Output(BaseModel):
    state: Literal["valid"]
    count: int


@pytest.mark.parametrize(
    ("script", "error", "attempts"),
    [
        (['{"state":"valid","count":2}'], None, 1),
        (["bad", "{}", '{"state":"valid","count":2}'], None, 3),
        (['{"state":"valid","count":"2"}'] * 3, "ERR_MODEL_JSON_SCHEMA", 3),
        (['{"state":"no","count":2}'] * 3, "ERR_MODEL_JSON_SCHEMA", 3),
        (['{"state":"valid","count":2,"extra":1}'] * 3, "ERR_MODEL_JSON_SCHEMA", 3),
        (["bad"] * 3, "ERR_MODEL_JSON_SYNTAX", 3),
    ],
)
def test_structured_repair_is_bounded_and_accounted(script, error, attempts):
    model = Model(provider="mock", name="mock", config_version="1", is_mock=True)
    provider = MockLLMProviderAdapter(model, script)
    settled = []
    gateway = ModelGateway(
        Router({"generation": (Binding(model, provider),)}),
        SimpleNamespace(check=lambda *args: None),
        SimpleNamespace(
            reserve=lambda *args: uuid4(),
            settle=lambda *args, **kwargs: settled.append(args),
        ),
    )
    req = LLMRequest(
        project_id=uuid4(),
        trace_id=uuid4(),
        task_type="generation",
        max_tokens=32,
        messages=(Message(role="user", content="fixture"),),
        schema_version="fixture-v1",
        prompt_template_version="fixture",
    )
    if error:
        with pytest.raises(ModelError, match=error):
            gateway.structured(uuid4(), req, Output)
    else:
        response, parsed = gateway.structured(uuid4(), req, Output)
        assert parsed.count == 2 and response.is_mock
    assert provider.calls == len(settled) == attempts
