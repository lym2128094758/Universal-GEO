import pytest

from geo.studio.bt2_candidate import attach, candidates, deduplicate
from geo.studio.fix001_pool import profile_pool

T = "岚湖设备功率为320瓦。青江服务台位于东门。"
Q = ["岚湖设备功率是多少瓦？", "青江服务台在哪里？"]


def rows():
    return [attach("test", T, r) for r in profile_pool(T, Q)["candidates"]]


def test_history_id_differs_from_operation():
    z = rows()
    r = next(r for r in z if r["operation"] == "E06")
    r = attach("test", T, r | {"id": "source-42"})
    assert r["candidate"]["operation_id"] == "E06"
    assert r["candidate"]["candidate_id"] == "source-42"
    assert r["candidate"]["strategy_id"] == 3


def test_drift_or_tampering_rejected():
    initial = rows()
    for delta in (
        {"operation": "E06"},
        {"strategy": 1},
        {"text": "forged"},
        {"id": "different"},
    ):
        r = initial[0] | delta
        with pytest.raises(ValueError):
            list(candidates(T, [r]))


def test_normalizing_separates_preferred_identity():
    z = list(candidates(T, rows()))
    assert deduplicate(z)[0]["id"] == "noop"
    assert len(deduplicate(z)) <= len(z)
    assert all(x["candidate"]["delivery_status"] == "UNAPPROVED" for x in z)
