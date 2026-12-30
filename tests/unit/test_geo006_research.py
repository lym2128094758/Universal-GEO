from datetime import UTC, datetime, timedelta

import pytest

from geo.experiments.geo006_feedback import Observation
from scripts.geo001_recount import read, rows
from scripts.geo006_audit import EXT, R2
from scripts.geo006_feedback import project
from scripts.geo006_outcomes import outcomes
from scripts.geo006_predict import binary, run, validate
from scripts.geo006_recheck import apply


@pytest.fixture(scope="module")
def records():
    return list(project())


def test_feedback_foreign_keys_and_unsettled(records):
    assert len(records) == len({(x.family, x.arm) for x in records}) == 640
    assert sum(len(x.offers) for x in records) == 4 * 915
    assert sum(x.execution == "REPLAYED" for x in records) == 2
    assert all(x.paired(datetime.now(UTC)) is None for x in records)
    assert all(x.adjudication_ref is None for x in records)
    assert sum(x.strict is None for x in records) == 12
    for rec, row in zip(records, rows(EXT / "feedback.csv"), strict=True):
        assert (rec.family, rec.arm, rec.chosen, rec.answer_ref or "UNKNOWN") == (
            row["family"],
            row["arm"],
            int(row["ordinal"]),
            row["answer_ref"],
        )


def timed(x):
    start = datetime(2026, 1, 1, tzinfo=UTC)
    return x.model_dump() | {
        n: start + timedelta(days=i)
        for i, n in enumerate(("available", "decided", "settled", "valid_until"))
    }


def test_cutoff_and_identity(records):
    orig, change = [
        Observation(**timed(next(x for x in records if x.execution == kind)))
        for kind in ("IDENTITY", "REPLAYED")
    ]
    cutoff = change.settled + timedelta(hours=1)
    assert orig.paired(cutoff) is None
    assert change.paired(change.settled) is None
    assert change.paired(change.valid_until) is None
    pair = change.paired(cutoff)
    assert pair.before == pair.after == 0 and pair.family == "R125"
    with pytest.raises(ValueError):
        change.paired(cutoff.replace(tzinfo=None))


@pytest.mark.parametrize(
    "attack",
    [
        "future",
        "unknown_time",
        "not_run",
        "duplicate",
        "no_baseline",
        "identity",
        "denied",
        "absent",
        "contradiction",
    ],
)
def test_feedback_fails_closed(records, attack):
    x = timed(next(o for o in records if o.execution == "REPLAYED"))
    items = x["offers"]
    chosen = next(i for i in items if i["ordinal"] == x["chosen"])
    source = next(i for i in items if i["operation"] == "ORIGINAL")
    if attack == "future":
        x["available"] = x["settled"]
    elif attack == "unknown_time":
        x["decided"] = None
    elif attack == "not_run":
        x["execution"] = "NOT_RUN"
    elif attack == "duplicate":
        x["offers"] = items + (chosen,)
    elif attack == "no_baseline":
        source["eligible"] = False
    elif attack == "identity":
        chosen["body_ref"] = source["body_ref"]
    elif attack == "denied":
        chosen["verification"] = "HARD_BLOCK"
    elif attack == "absent":
        x["answer_ref"] = None
    else:
        x.update(strict=True, answer_match=False)
    with pytest.raises(ValueError):
        Observation(**x)


@pytest.mark.parametrize(
    "field,val",
    [
        ("fold", "9"),
        ("question", "1"),
        ("edit", "0"),
        ("action", "PICK"),
        ("delta_match", "2"),
        ("delta_strict", "2"),
    ],
)
def test_label_and_assignment_binding(field, val):
    data = rows(EXT / "learning.csv")
    data[0][field] = val
    with pytest.raises(ValueError):
        validate(data)


def test_retrieval_counts_both_questions():
    stats, estimates = binary(
        [{"family": "case", "S3": "2"}, {"family": "case", "S3": "UNKNOWN"}],
        "retrieval_up",
    )
    assert stats["events"] == stats["missing"] == 1 and not estimates


def test_predictions_replay():
    assert read(EXT / "fold_audit.json")["cross_after"] == 0
    for name, values in run(rows(EXT / "learning.csv")).items():
        if name.endswith(".json"):
            assert values == read(EXT / name)
        else:
            expected = rows(EXT / name)
            for computed, saved in zip(values, expected, strict=True):
                assert computed.keys() == saved.keys()
                for field, v in computed.items():
                    if isinstance(v, float):
                        assert v == pytest.approx(
                            float(saved[field]), abs=1e-7, rel=1e-7
                        )
                    else:
                        assert str(v) == saved[field]


def test_guard_cannot_promote():
    audit = rows(R2 / "guard.csv")
    next(x for x in audit if x["before"] == "0")["after"] = "1"
    with pytest.raises(ValueError):
        apply(rows(R2 / "offers.csv"), audit)


def test_actual_outcomes_before_after():
    result, stats = outcomes()
    assert stats == read(R2 / "outcomes.json")
    assert [{k: str(v) for k, v in r.items()} for r in result] == rows(
        R2 / "outcomes.csv"
    )
    assert len(result) == 640
    for a, b in zip(result, rows(R2 / "rechecked.csv"), strict=True):
        assert all(a[n] == b[n] for n in ("family", "arm_id", "body_id"))
        assert a["delivery"] == a["technical"] == "NOT_RUN"
        assert a["claim_support"] == a["causal"] == "UNKNOWN"
    for arm in "ABCD":
        s = stats[arm]["strict"]
        assert s["ones"] == 31 and s["observed"] == 157
        assert s["vs_original"]["linked_net_bounds"] == [0, 0]
