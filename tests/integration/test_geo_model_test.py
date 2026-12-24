import json

import httpx
import pytest

from geo.infrastructure.llm.adapter import ModelError
from geo.infrastructure.llm.openai_compat import OpenAICompatible
from scripts.geo_model_001b_probe import MODEL, PROMPT
from scripts.geo_model_test import prepare, probe, probe_request


def test_r1_probe_reuses_scope_and_books_once(wp04, tmp_path, monkeypatch, capsys):
    assert prepare(wp04.db, tmp_path) == prepare(wp04.db, tmp_path)
    project, material = prepare(wp04.db, tmp_path)
    request, fingerprint = probe_request(wp04.db, project, material)
    assert request.material_ids == ()
    calls = []

    async def respond(self, outbound, schema, timeout):
        calls.append(outbound)
        assert (tmp_path / "reservation.json").exists()
        assert self._body(outbound, schema)["messages"] == [
            {"role": "user", "content": PROMPT}
        ]
        return httpx.Response(
            200,
            json={
                "model": MODEL,
                "choices": [
                    {
                        "message": {"content": "GEO模型连接成功。"},
                        "finish_reason": "stop",
                    }
                ],
                "usage": {
                    "prompt_tokens": 21,
                    "completion_tokens": 14,
                    "total_tokens": 35,
                    "completion_tokens_details": {"reasoning_tokens": 5},
                },
            },
        )

    monkeypatch.setattr(OpenAICompatible, "_post", respond)
    monkeypatch.setenv("GEO_INTERN_MODEL", MODEL)
    monkeypatch.setenv("GEO_INTERN_API_KEY", "test-only-mock-credential")
    monkeypatch.setattr("builtins.input", lambda _: "")
    assert probe(wp04.db, tmp_path, project, material) == 2
    assert not calls
    monkeypatch.setattr("builtins.input", lambda _: "CONFIRM-1214")
    assert probe(wp04.db, tmp_path, project, material) == 0
    with pytest.raises(ModelError, match="ERR_PROBE_ALREADY_RESERVED"):
        probe(wp04.db, tmp_path, project, material)
    assert len(calls) == 1
    receipt = json.loads((tmp_path / "receipt.json").read_text(encoding="utf-8"))
    assert receipt["usage"]["reasoning_tokens"] == 5
    assert receipt["request_sha256"] == fingerprint
    assert receipt["usage_cost_upper_bound_ink_points"] == "0.077000000000"
    assert receipt["ledger_call_id"]
    output = capsys.readouterr().out
    assert "GEO模型连接成功。" in output and "test-only-mock-credential" not in output
    with wp04.db.connect() as db:
        row = db.exec_driver_sql(
            "SELECT status,charged_ink_points FROM geo_core.cost_ledger"
        ).one()
        assert row == ("pending", None)
        assert (
            db.exec_driver_sql(
                "SELECT count(*) FROM geo_core.llm_external_grants"
            ).scalar_one()
            == 0
        )


def test_legacy_reservation_is_not_reset(wp04, tmp_path):
    project, material = prepare(wp04.db, tmp_path)
    (tmp_path / "reservation.json").write_text("{}", encoding="utf-8")
    with pytest.raises(ModelError, match="ERR_PROBE_ALREADY_RESERVED"):
        probe(wp04.db, tmp_path, project, material)
