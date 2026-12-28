"""Public anonymous totals, family denominators and no false approvals."""

import csv
import json
from collections import Counter
from pathlib import Path


def test_anonymous_case_totals():
    base = Path(__file__).resolve().parents[2] / "research" / "review" / "engine-v4"
    stats = json.loads((base / "v4-cases.json").read_text(encoding="utf8"))
    with (base / "v4-cases.csv").open(encoding="utf-8-sig", newline="") as f:
        data = list(csv.DictReader(f))
    assert len(data) == stats["cases"] == 36
    assert {x["case"] for x in data} == {f"N{i:03}" for i in range(1, 37)}
    assert (
        not {"original", "text", "query", "prompt", "answer", "quote", "title"}
        & data[0].keys()
    )
    assert {x["hidden_count"] for x in data} == {"1", "2"}
    for k, name in [
        ("candidates", "candidate_count"),
        ("reviews", "reviewed"),
        ("hidden_questions", "hidden_count"),
    ]:
        assert stats[k] == sum(int(x[name]) for x in data)
    assert (
        stats["reviews"] == 72
        and stats["review_requests"] == 144
        and stats["human"] == 0
    )
    assert stats["no_slot"] == sum(x["geo_state"] == "NO_SLOT" for x in data)
    assert stats["sectors"] == dict(Counter(x["sector"] for x in data))
    assert stats["selected"] == dict(Counter(x["selected"] for x in data))
    for arm, metrics in stats["result"].items():
        for k, v in metrics.items():
            assert sum(int(x[arm + "_" + k]) for x in data) == v
        for x in data:
            assert (
                0
                <= int(x[arm + "_strict"])
                <= int(x[arm + "_correct"])
                <= int(x["hidden_count"])
            )
    for arm, labels in stats["verdicts"].items():
        assert labels == dict(Counter(x[arm + "_review"] for x in data))
        assert "NOT_RUN" not in labels
    for k, n in stats["tags"].items():
        assert n == sum(int(x[k]) for x in data)
    assert stats["tags"]["已证实误阻"] == 0
    assert all(
        x["NO_OP_strict"] == x["V4_strict"] and x["V4_changed"] == "0"
        for x in data
        if x["selected"] == "noop"
    )
