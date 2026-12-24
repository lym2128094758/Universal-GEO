from types import SimpleNamespace
from uuid import uuid4

from geo.infrastructure.llm.adapter import ModelError
from scripts.geo_model002_r1_run import control, save


def test_control_reuses_saved_output_budget_for_recovery(tmp_path, monkeypatch):
    source = "冻结的虚构原文。"
    case = {"id": "fixture", "source": source, "frozen": []}
    query = {"id": "q1", "query": "原文怎样说明？", "intent": "information"}
    query_id = uuid4()
    policy = SimpleNamespace(project=uuid4())
    model = SimpleNamespace(
        name="fixture-model", capabilities=SimpleNamespace(max_output=32768)
    )
    requests = []

    def capture(tenant, request):
        requests.append(request)
        raise ModelError("ERR_DISPATCH_RECONCILIATION_REQUIRED", ambiguous=True)

    monkeypatch.setattr("scripts.geo_model002_r1_run.grant", lambda *args: None)
    gateway = SimpleNamespace(generate=capture)
    save(tmp_path / "B-request.json", {"request": {"max_tokens": 4096}})
    for arm in ("B", "C"):
        result = control(
            None,
            case,
            query,
            query_id,
            arm,
            policy,
            uuid4(),
            [],
            (model, gateway),
            tmp_path,
        )
        assert result["retained"] == source
        assert result["reason"] == "ERR_DISPATCH_RECONCILIATION_REQUIRED"

    assert [r.max_tokens for r in requests] == [4096, 32768]
