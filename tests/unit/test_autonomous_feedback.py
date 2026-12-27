from datetime import UTC, datetime, timedelta

import pytest

from geo.build_learning.paired_feedback import Feedback, observed_values, point_in_time

TIME = datetime(2026, 12, 27, tzinfo=UTC)


def row(family="family1", b=1, a=0, grant=None):
    return Feedback(
        family,
        "source",
        "layout",
        TIME,
        TIME,
        TIME + timedelta(minutes=1),
        TIME + timedelta(days=7),
        b,
        a,
        2,
        "LOCAL_LEXICAL",
        grant,
    )


def test_aggregate_counts_clusters_and_pit_blocks_future_and_revoked():
    cutoff = TIME + timedelta(hours=1)
    rows = [row(), row(a=1), row("family2", b=0, a=1, grant="approved")]
    assert point_in_time(rows, before=TIME) == []
    assert len(point_in_time(rows, before=cutoff, exclude_families=["family2"])) == 2
    assert len(point_in_time(rows, before=cutoff, revoked=["approved"])) == 2
    stats = observed_values(rows)[0]
    assert stats["independent_families"] == 2 and stats["family_weighted_mean"] == 0.25
    with pytest.raises(ValueError, match="future"):
        Feedback(
            "family",
            "source",
            "layout",
            TIME,
            TIME + timedelta(days=1),
            TIME + timedelta(minutes=1),
            TIME + timedelta(days=7),
            0,
            1,
            2,
            "LOCAL_LEXICAL",
        )
