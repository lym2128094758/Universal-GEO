from datetime import UTC, datetime, timedelta

import pytest

from scripts.bt5_life import aggregate, feedback, monitor, scenarios


def example():
    return {
        "family": "F1",
        "body": "1",
        "candidate": "edit-1",
        "mechanism": "move",
        "strategy_ref": "ref",
        "operation_ref": "op",
        "edit_version": "v",
        "changed": "1",
        "risk": "UNKNOWN",
        "gate": "REVIEW_REQUIRED",
        "primary_delta": "1",
        "secondary_delta": "-1",
        "answer_delta": "",
        "citation_delta": "",
        "production": "False",
        "dsl_executed": "0",
    }


def test_replays_are_not_new_feedback():
    row = example()
    ledger = feedback([row, row, row | {"candidate": "alias"}], "2025-01-01")
    assert len(ledger) == 4
    [summary] = aggregate(ledger)
    assert summary["bodies"] == 1 and summary["questions"] == 2 and summary["down"] == 1
    assert summary["formal_state"] is None and not summary["production_update"]
    for override in (
        {"production": "True"},
        {"citation_delta": "0"},
        {"primary_delta": "0"},
        {"candidate": "alias", "primary_delta": "0"},
    ):
        with pytest.raises(ValueError):
            feedback([row, row | override], "2025-01-01")


def test_isolated_transition_checks():
    results = scenarios()
    for key in ("ttl", "version", "incident", "losses"):
        assert results[key]["pause_recommended"]
        assert results[key]["dry_run_path"][-1] == "S11_REVERIFY_OR_REVISE"
    assert not results["swing"]["pause_recommended"]
    assert results["simulated_complete_review"] == "S7_CONDITIONAL_CANARY"
    assert results["simulated_rollback"]["restored_weight"] == 1
    assert sum(v == "BLOCKED" for v in results.values()) == 3


def test_invalid_observation_window():
    now = datetime.now(UTC)
    with pytest.raises(ValueError):
        monitor(now, now - timedelta(days=1), "v1", "v2", [])
