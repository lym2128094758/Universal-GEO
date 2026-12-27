import json

import pytest

from geo.studio.engine_shadow import FEATURES, VERSION, advise, load
from scripts.engine_train import dataset, file_hash, fit, grouped


def fixtures():
    return [
        {
            "family": "F" + str(i),
            "arm": "A3",
            "source": str(i),
            "body": "v" + str(i),
            "request": str(i),
            "reference": "0",
            "version": VERSION,
            "features": [float(i)] * len(FEATURES),
            "target": 0.5 if i % 2 else -0.5,
            "operation": "OP_03B",
            "engine": "GE-02",
            "query_cluster": "hidden0",
            "gate": "PASS",
            "approved": False,
            "model": "qwen25_15b",
            "fee": 0,
            "available_ns": i + 1,
        }
        for i in range(8)
    ]


def test_ingest_time_revoke_and_feature_leak(tmp_path):
    path = tmp_path / "ledger.sqlite"
    rows = fixtures()
    assert len(dataset(path, rows, 4)) == 4
    assert len(dataset(path, rows + rows, 8)) == 8
    assert len(dataset(path, [], 8, ["F2"])) == 7
    assert len(dataset(path, rows, 8)) == 7
    assert (tmp_path / "REVOKED").is_file()
    for changes in (
        {"gold": 1},
        {"features": []},
        {"gate": "REVIEW"},
        {"target": None},
        {"version": "stale"},
        {"target": 0.5},
    ):
        with pytest.raises(ValueError):
            dataset(path, [rows[0] | changes], 8)
    with pytest.raises(ValueError):
        grouped([*rows, rows[0] | {"family": "CLONE"}])


def test_trusted_shadow_and_revoked_model(tmp_path, monkeypatch):
    m = fit(fixtures()) | {"mae": 0.1}
    path = tmp_path / "model.json"
    path.write_text(json.dumps(m))
    digest = file_hash(path)
    assert load(path, digest)["preferences"] == 8
    monkeypatch.setenv("GEO_SHADOW_MODEL", str(path))
    monkeypatch.setenv("GEO_SHADOW_SHA256", digest)
    opt = {
        "text": "问：地点？\n答：维修站在社区东侧。",
        "method": "短答",
        "status": "REVIEW_REQUIRED",
        "wp13": "PASS",
        "queries": [{"delta": 0}],
    }
    args = ("维修站在社区东侧。", ["地点？", "何时？"], [opt])
    assert advise(*args)["official"] == "NO_OP"
    assert advise(*args, timeout=-1)["state"] == "FALLBACK"
    (tmp_path / "REVOKED").write_text("hold")
    assert advise(*args)["reason"] == "REVOKED"
    path.write_text("{}")
    assert advise(*args)["reason"] == "DIGEST"
    monkeypatch.delenv("GEO_SHADOW_MODEL")
    assert advise(*args)["reason"] == "MODEL_MISSING"


def test_refuse_invalid_feature_schema(tmp_path):
    path = tmp_path / "bad"
    for diff in (
        {"features": ["bad"]},
        {"scale": [0] * len(FEATURES)},
        {"version": "X"},
        {"ridge": [1e309] * len(FEATURES)},
    ):
        path.write_text(json.dumps(fit(fixtures()) | diff))
        with pytest.raises(ValueError):
            load(path, file_hash(path))
