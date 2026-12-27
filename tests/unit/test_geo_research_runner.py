import pytest

from geo.build_strategy import fingerprint
from scripts.geo_research_runner import run_items


def test_checkpoint_reuses_successful_rows_and_retries_only_failures(tmp_path):
    jobs = ["first", "second"]
    calls = []

    def operation(value):
        calls.append(value)
        if value == "second" and calls.count(value) == 1:
            raise RuntimeError("fixture failure")
        return {"digest": fingerprint(value)}

    first = run_items(jobs, tmp_path, "source01", operation)
    assert [row["status"] for row in first["jobs"].values()] == ["COMPLETED", "FAILED"]
    second = run_items(jobs, tmp_path, "source01", operation)
    assert [row["status"] for row in second["jobs"].values()] == [
        "COMPLETED",
        "COMPLETED",
    ]
    assert calls == ["first", "second", "second"]
    with pytest.raises(ValueError, match="different configuration"):
        run_items(jobs, tmp_path, "new version", operation)
