"""Prove that changing held-out answers cannot modify that fold's predictions."""

from pathlib import Path

import pytest

from scripts.bt3_gain_policy import crossfit, feature_vector, select
from scripts.bt3_gain_stats import observations
from scripts.bt3_gain_verify import check_records, load, verify

ROOT = Path("research/review/core-breakthrough003")


def test_no_future_or_held_out_features():
    rows = [r for r in observations(ROOT) if r["eligible"] and not r["role"]]
    altered = [
        r
        | {
            "adopted": 0,
            "correct": 0,
            "joint": 0,
            "hit": 0,
            "projected_future": 9,
            "evidence_bm25": -123,
        }
        if int(r["family"][1:]) % 5 == 0
        else r
        for r in rows
    ]
    assert list(map(feature_vector, rows)) == list(map(feature_vector, altered))
    original = crossfit(rows)
    ablation = crossfit(altered)
    assert all(ablation[k] == p for k, p in original.items() if p["fold"] == 0)
    assert any(ablation[k] != p for k, p in original.items() if p["fold"] != 0)
    with pytest.raises(ValueError, match="qualified"):
        crossfit([rows[0] | {"role": 1}])
    with pytest.raises(ValueError, match="nested"):
        crossfit([rows[0] | {"joint": 0, "adopted": 1}])
    with pytest.raises(ValueError, match="ineligible"):
        select([rows[0] | {"eligible": 0}], original)


def test_independent_recount_and_record_corruption():
    report = verify(ROOT)
    assert report["strict"]["cheap_layout"] == 51
    assert report["strict"]["staged"] == 50
    assert report["eligible_quadrants"] == [[0, 183, 11], [27, 563, 66], [12, 174, 10]]
    rows = load(ROOT, "observations")
    with pytest.raises(ValueError, match="duplicate"):
        check_records(rows + [rows[0]])
    with pytest.raises(ValueError, match="request"):
        check_records(rows + [rows[0] | {"family": "foreign"}])
