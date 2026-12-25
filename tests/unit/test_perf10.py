"""Performance harness integrity. No fragile wall-time thresholds."""

from contextlib import ExitStack

import pytest
from sqlalchemy import create_engine

from scripts import perf10_eval


def test_six_reproducible_unicode_tiers():
    assert perf10_eval.SIZES == (500, 2000, 5000, 10000, 30000, 100000)
    for size in perf10_eval.SIZES:
        body = perf10_eval.article_of_size(size)
        assert len(body) == size and len(body.encode()) > size
        assert body == perf10_eval.article_of_size(size) and "#### 预约须知" in body


def test_measurement_uses_real_edit_and_restores_instrumentation():
    original = perf10_eval.flow.choices
    row = perf10_eval.measure(1300)
    assert row["status"] == "MEASURED" and row["candidate_sha256"] != row["sha256"]
    assert row["parse_calls"] == 1 and row["original_hash_calls"] == 1
    assert row["operation"] == "OP_11A" and row["patch_status"] == "MATCH"
    assert row["frozen_features"] == 20 and row["research_features"] >= 11
    assert row["retrieval_hits"] and row["visits"] and row["actions"]
    assert (
        row["sqlalchemy_statements"] == 0
        and row["rss_peak_bytes"] >= row["rss_baseline_bytes"]
    )
    assert all(row[k + "_ms"] > 0 for k in perf10_eval.REQUIRED)
    assert perf10_eval.flow.choices is original


def test_sql_counter_is_live_and_detaches_after_scope():
    engine = create_engine("sqlite://")
    meter = perf10_eval.Meter("unit")
    with engine.connect() as db:
        with ExitStack() as stack:
            meter.instrument(stack)
            db.exec_driver_sql("SELECT 1")
            db.exec_driver_sql("SELECT 2")
        db.exec_driver_sql("SELECT 3")
    assert meter.calls["sql"] == 2


def test_previous_tier_cannot_be_replaced(tmp_path):
    target = tmp_path / "baseline.json"
    target.write_text("original")
    with pytest.raises(FileExistsError):
        perf10_eval.read_tier(500, target)
    assert target.read_text() == "original"


def test_service_log_excludes_exception_payload_and_request():
    import logging
    import sys

    from geo.studio.__main__ import SafeFormatter

    try:
        raise ValueError("unpublished draft")
    except ValueError:
        entry = logging.LogRecord(
            "uvicorn.error", 40, "", 1, "/draft?id=private", (), sys.exc_info()
        )
    got = SafeFormatter().format(entry)
    assert "ValueError" in got and "private" not in got and "draft" not in got
