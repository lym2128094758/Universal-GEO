from datetime import UTC, datetime
from types import SimpleNamespace
from uuid import uuid4

import pytest

from geo.studio.gateway import Governor, ModelError, Usage, catalogue, select


def test_route_pause_and_unsettled():
    now = datetime(2026, 12, 25, tzinfo=UTC)
    p = catalogue()[2]
    with pytest.raises(ValueError):
        select([p], "改写", now, 10, 20, "墨点")
    p = p.model_copy(
        update={
            "validation": "LOCAL_VERIFIED",
            "context": 120,
            "max_output": 64,
            "id": "sim",
        }
    )
    assert select([p], "改写", now, 10, 20, "墨点") == p
    g = Governor()
    req = SimpleNamespace(trace_id=uuid4(), model=p.id, max_tokens=20)

    def fake(*args):
        return SimpleNamespace(
            text="{}",
            trace_id=req.trace_id,
            model=p.id,
            finish_reason="length",
            usage=Usage(prompt_tokens=4, completion_tokens=20, reasoning_tokens=20),
        )

    assert g.once(req, p, now, fake, schema={"type": "object"}) is None
    assert g.paused == ["EXHAUSTED", "EMPTY_JSON"]
    with pytest.raises(ValueError):
        g.once(req, p, now, fake)
    g.review("local", "checked")
    with pytest.raises(ValueError):
        g.once(req, p, now, fake)
    g.review("local", "new request")
    req.trace_id = uuid4()

    def fail(*args):
        raise ModelError("ERR_PROVIDER_HTTP_429")

    assert g.once(req, p, now, fail) is None
    assert g.paused == ["ERR_PROVIDER_HTTP_429"] and g.ledger[-1]["actual"] is None
