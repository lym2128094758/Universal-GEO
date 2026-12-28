import pytest

from scripts.bt_history import ROOT, table
from scripts.bt_sparse import fit, metrics, posterior


def test_grouped_refit():
    hub = ROOT / "breakthrough001"
    data = [r for r in table(hub / "menu.csv") if r["arm"] != "A0"]
    stats = metrics(fit(data))
    assert len(data) == 471
    for expected, got in zip(table(hub / "sparse-metrics.csv"), stats, strict=True):
        assert got["model"] == expected["model"] and got["nonzero"] == 76
        for m in ("mae", "nonzero_mae", "zero_mae", "rmse"):
            assert got[m] == pytest.approx(float(expected[m]), abs=1e-7)
    assert posterior([], [], ["new"])[0] == pytest.approx(0.5)
    row = dict(data[0])
    row["fold"] = str((int(row["fold"]) + 1) % 5)
    data[0] = row
    with pytest.raises((ValueError, AssertionError)):
        fit(data)
