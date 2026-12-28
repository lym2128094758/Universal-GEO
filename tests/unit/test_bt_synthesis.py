import pytest

from scripts.bt_history import ROOT, table
from scripts.bt_synthesis import pairs, run


def test_rebuild_tables(tmp_path):
    d = ROOT / "breakthrough001"
    run(d, tmp_path)
    for name in ["retention.csv", "contrasts.csv", "primary-pathways.csv"]:
        assert table(tmp_path / name) == table(d / name)
    pathways = table(d / "primary-pathways.csv")
    assert sum(int(r["n"]) for r in pathways) == 204
    cases = [
        int(r["net"]) for r in table(d / "retention.csv") if r["decision"] != "edit"
    ]
    assert (len(cases), sum(x > 0 for x in cases), sum(x < 0 for x in cases)) == (
        175,
        29,
        14,
    )
    with pytest.raises(ValueError, match="duplicate"):
        pairs([{"role": "0", "family": "x", "arm": "A3"}] * 2)
    assert len(table(d / "matrix.csv")) == 7
    assert len(table(d / "answers.csv")) == 25
