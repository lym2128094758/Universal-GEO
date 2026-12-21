from uuid import uuid4

import pytest

from geo.infrastructure.llm.adapter import LLMRequest, Message, Model
from geo.infrastructure.llm.config import reload_routes
from geo.infrastructure.llm.mock import MockLLMProviderAdapter
from geo.infrastructure.llm.router import Binding, Router


def test_config_swap_keeps_inflight_binding_and_rejects_invalid_reload(tmp_path):
    old = Model(provider="mock", name="old", config_version="fixture", is_mock=True)
    router = Router({"generation": (Binding(old, MockLLMProviderAdapter(old, [])),)})
    request = LLMRequest(
        project_id=uuid4(),
        trace_id=uuid4(),
        task_type="generation",
        messages=(Message(role="user", content="fixture"),),
        max_tokens=10,
        prompt_template_version="fixture",
    )
    in_flight = router.snapshot(request)
    cfg = tmp_path / "models.json"
    cfg.write_text(
        '{"models":{"new":{"model":{"provider":"mock","name":"new","config_version":"fixture","is_mock":true}}},"routes":{"generation":["new"]}}'
    )
    reload_routes(router, cfg)
    assert (
        in_flight[0].model.name == "old"
        and router.snapshot(request)[0].model.name == "new"
    )
    cfg.write_text('{"models":{},"routes":{"generation":["missing"]}}')
    with pytest.raises(KeyError):
        reload_routes(router, cfg)
    assert router.snapshot(request)[0].model.name == "new"
