"""Full-size synthetic panels, no evaluation materials or generation services."""

import csv
import json
from types import SimpleNamespace

import pytest

from scripts import bt5_recount as independent
from scripts import bt5_stats as stats


def panel():
    rows = []
    for i, k in enumerate(stats.IDS):
        for view in stats.VIEWS:
            for arm in stats.ARMS:
                seen = not (arm == "C" and i in (8, 9) or arm == "E" and i in (10, 11))
                success = arm == "E" and i < 8 or arm == "C" and i in (0, 12)
                answer = int(success) if seen else ""
                safe = not (arm == "E" and i in (2, 11))
                rows.append(
                    [
                        k,
                        arm,
                        view,
                        3,
                        int(seen),
                        answer,
                        answer,
                        answer,
                        int(safe),
                        0,
                        1,
                        1,
                        "",
                        0,
                    ]
                )
    return rows


def csvfile(tmp_path, rows):
    src = tmp_path / "synthetic.csv"
    with src.open("w", encoding="utf8", newline="") as f:
        w = csv.writer(f)
        w.writerow(stats.FIELDS)
        w.writerows(rows)
    return src


def test_recount_from_permuted_ledger(tmp_path):
    src = csvfile(tmp_path, reversed(panel()))
    result = stats.run(src, tmp_path / "local", tmp_path / "published")
    c = result["primary"]["C"]
    assert (c["e"], c["comparator"]) == (7, 2)
    assert (c["wins"], c["losses"], c["ties"]) == (6, 1, 113)
    assert c["exact_p"] == pytest.approx(0.125)
    assert c["complete_n"] == 116 and c["complete_delta"] == pytest.approx(5 / 116)
    assert c["lower_missing"] == pytest.approx(3 / 120)
    assert c["upper_missing"] == pytest.approx(6 / 120)
    assert c["relative"] == 2.5
    assert result["primary"]["FIXED"]["relative"] is None
    assert result["primary"]["FIXED"]["holm_p"] == pytest.approx(3 / 64)
    recount = json.loads(
        (tmp_path / "published/stats-recount.json").read_text(encoding="utf8")
    )
    assert not independent.differences(recount, result)
    c["ci_low"] += 0.1
    assert independent.differences(recount, result) == ["C.ci_low"]


@pytest.mark.parametrize(
    "problem", ["duplicate", "absent", "query", "missing", "strict", "id"]
)
def test_reject_inconsistent_grid(tmp_path, problem):
    rows = panel()
    if problem == "duplicate":
        rows[1] = rows[0]
    elif problem == "absent":
        rows.pop()
    elif problem == "query":
        rows[0][3] = 4
    elif problem == "missing":
        rows[0][4] = 0
    elif problem == "strict":
        rows[0][7] = 1
    elif problem == "id":
        rows[0][0] = "T001"
    path = csvfile(tmp_path, rows)
    for check in (stats.load, independent.recount):
        with pytest.raises(ValueError):
            check(path)


def test_no_publication_when_independent_result_differs(tmp_path, monkeypatch):
    mock = {"sha256": "x", "primary": {}}
    monkeypatch.setattr(stats, "compute", lambda src: (mock, [], []))
    monkeypatch.setattr(
        stats.subprocess,
        "run",
        lambda *a, **kw: SimpleNamespace(stdout='{"sha256":"y","primary":{}}'),
    )
    with pytest.raises(ValueError, match="publication stopped"):
        stats.run("unused", tmp_path / "local", tmp_path / "public")
    assert not (tmp_path / "public").exists()
    assert (tmp_path / "local/recount-discrepancy.json").is_file()


def test_ties_missing_zero_and_power():
    miss = [{"safe": 1, "observed": 0, "strict": 0}] * 120
    r = stats.pair(miss, miss, stats.np.arange(120).reshape(1, 120), True)
    assert r["exact_p"] == 1 and r["ties"] == 120 and r["complete_delta"] is None
    assert (r["lower_missing"], r["upper_missing"]) == (-1, 1)
    assert stats.holm([0.5, 0.02, 0.02]) == [0.5, 0.06, 0.06]
    assert stats.sensitivity(5) is None
    assert stats.sensitivity(120) == pytest.approx(0.29809883582638)
