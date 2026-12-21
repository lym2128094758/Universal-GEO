"""Offline transport classification, retry ceiling, and pinned provider snapshots."""

from uuid import uuid4

import httpx
import pytest

from geo.infrastructure.llm.adapter import LLMRequest, Message, Model, ModelError
from geo.infrastructure.llm.openai_compat import OpenAICompatible


@pytest.mark.parametrize(
    ("failure", "retryable", "ambiguous"),
    [
        (httpx.ConnectTimeout, True, False),
        (httpx.ReadTimeout, False, True),
    ],
)
def test_timeouts_distinguish_dispatch_uncertainty(failure, retryable, ambiguous):
    def handler(req):
        raise failure("fixture", request=req)

    model = Model(provider="test", name="alias", config_version="v1")
    request = LLMRequest(
        project_id=uuid4(),
        trace_id=uuid4(),
        task_type="generation",
        messages=(Message(role="user", content="fixture"),),
        max_tokens=20,
        prompt_template_version="fixture",
    )
    with httpx.Client(transport=httpx.MockTransport(handler)) as client:
        adapter = OpenAICompatible(
            model, "https://example.invalid", "fixture", client=client
        )
        with pytest.raises(ModelError) as error:
            adapter.generate(request, None, 1)
    assert (error.value.retryable, error.value.ambiguous) == (retryable, ambiguous)
