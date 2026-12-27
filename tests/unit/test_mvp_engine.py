import pytest

from geo.build_lab.mvp_engine import PROFILES, profile, retrieve


def test_six_modes_bound():
    docs = {
        "T0": "设备甲的功率为二十千瓦。",
        "C0": "设备乙的容量为十二升。",
        "T1": "设备甲的功率为二十千瓦。",
    }
    for k in PROFILES:
        c = profile(k)
        if k in ("GE-03", "GE-04"):
            with pytest.raises(ValueError):
                retrieve(c, "设备功率", docs)
            continue
        r = retrieve(c, "设备功率", docs)
        assert len(r["parts"]) == 2 and r["used"] <= 256
        if k == "GE-06":
            assert r["trace"]["other_source"] == "C0"
        if k == "GE-05":
            assert len(r["trace"]["expanded"]) >= 2
    with pytest.raises(ValueError):
        profile("GE-04", reranker="neural")
    with pytest.raises(ValueError):
        profile("GE-06", max_rounds=1)
