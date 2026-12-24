"""Independent acceptance against the frozen missingness and isolation requirements."""

from datetime import UTC, datetime
from math import isclose
from random import Random

import pytest

from geo.build_lab.stats import aggregate
from geo.build_learning.warehouse import build_snapshot
from geo.build_planning.reward import settle
from geo.studio.article import timeline
from geo.studio.dr2 import DB, fingerprint, inspect_manifest
from geo.studio.lab2_learning import qualification, simulate
from geo.studio.obs2 import fixtures, import_demo, summarize
from geo.studio.observe import snapshot
from geo.studio.review2 import local_reward


def _record(when, value):
    return {
        "source": "S",
        "id": "item",
        "authorized": True,
        "reviewed": True,
        "subject": "青岚",
        "attribute": "学费",
        "recorded": when,
        "start": "2020-01-01",
        "end": "2099-01-01",
        "quote": value,
        "source_text": value,
        "span": [0, len(value)],
        "value": value,
        "version": "local",
        "grade": "A",
    }


def test_compact_date_cannot_override_newer_knowledge():
    for old, new in [("20260101", "2026-12-01"), ("2026-01-01", "2026-12-01")]:
        records = [_record(old, "1元"), _record(new, "2元")]
        try:
            checked = timeline(records, "2026-12-24")
        except ValueError:
            if old == "20260101":
                continue
            raise
        assert checked[0]["evidence"][0]["value"] == "2元"


def test_relabeling_one_source_cannot_put_it_in_two_partitions():
    s = simulate(7001, "independent")
    a, b = s["rows"][:2]
    rows = [
        {**a, "root_family_id": "fam-a"},
        {
            **b,
            "source_id": a["source_id"],
            "source_version": a["source_version"],
            "root_family_id": "fam-b",
            "decided_at": "2026-03-02T00:00:00Z",
            "available_at": "2026-03-02T00:00:01Z",
        },
    ]
    for records in (rows, rows[::-1]):
        result = build_snapshot(
            records,
            space=s["space"],
            train_until=s["train_until"],
            dev_until=s["dev_until"],
            as_of=s["as_of"],
        )
        assert result["quality"]["retained"] == 0
        assert sum(result["quality"]["rejected"].values()) == 2


def test_unobserved_brand_status_is_not_evidence_of_citation_only():
    base = import_demo(fixtures(), True)[0]
    [agg] = summarize([{**base, "brand_count": None, "citation": True}])
    assert agg["mentions"] is None and agg["mention"] is None
    assert agg["citation"] == 1 and agg["citation_only"] is None
    [known] = summarize([{**base, "brand_count": 0, "citation": True}])
    assert known["mention"] == 0 and known["citation_only"] == 1


def test_url_only_brand_is_not_a_textual_mention():
    for ref in [
        "[1]。\n[1]: https://example.org/松溪中心",
        "[1](https://example.org/松溪中心)",
    ]:
        answer = "见来源" + ref
        row = snapshot({**fixtures()[0], "answer": answer, "sources": []})
        assert not row["mentions"]
        visible = "松溪中心，" + answer
        [hit] = snapshot({**fixtures()[0], "answer": visible, "sources": []})[
            "mentions"
        ]
        assert visible[hit["offset"] :].startswith("松溪中心")


def test_randomized_trajectory_terminal_gain_is_never_double_counted():
    rng = Random(90741)
    for _ in range(250):
        n = rng.randrange(0, 17)
        potentials = [rng.uniform(-2.5, 2.5) for _ in range(n + 1)]
        costs = [rng.random() for _ in range(n)]
        value = rng.uniform(-3.0, 3.0)
        process, residual, net = settle(potentials, value, costs)
        assert len(process) == n and isclose(
            sum(process) + residual, net, abs_tol=1e-11
        )
        assert isclose(net, value - sum(costs), abs_tol=1e-11)


def test_intersection_aligned_family_denominators_and_missingness():
    rows = []
    for f, values in [
        ("alpha", [(0, 1), (0, 0), (None, 1)]),
        ("beta", [(1, 0)]),
        ("gamma", [(1, None)]),
    ]:
        for i, pair in enumerate(values):
            for arm, value in zip("AB", pair, strict=True):
                rows.append(
                    {
                        "arm": arm,
                        "family": f,
                        "platform": "local",
                        "query_id": i,
                        "score": value,
                    }
                )
    report = aggregate(rows, metric="score", arms=["A", "B"])
    paired = report["contrasts"]["B"]
    assert paired["mean"] == -0.25 and paired["n"] == 2
    assert paired["paired_queries"] == 3 and paired["missing_pairs"] == 2
    assert all(v["complete_mean"] is None for v in report["arms"].values())
    with pytest.raises(ValueError):
        aggregate([*rows, rows[-1]], metric="score")


def test_editor_feedback_never_authorizes_external_settlement():
    result = local_reward("需携带证件。", "请携带证件。", ["预约要求"])
    assert result["business"] is None and result["actual_cost"] is None
    assert not result["publication"]
    assert result["delta"]["business"] is None
    screen = qualification(
        {
            "authorized": True,
            "actual": None,
            "feedback_time": "2030-02-01",
            "verdict": "PASS",
            "propensity": 0,
        },
        datetime(2026, 1, 1, tzinfo=UTC),
    )
    assert "OUTCOME" in screen["screen"] and "NO_PROPENSITY" in screen["causal_screen"]
    assert (
        not screen["training"]
        and not screen["causal"]
        and screen["business_settlement"] is None
    )


def test_corrupt_recovery_manifest_is_rejected_before_restore(tmp_path):
    folder = tmp_path / ("1" * 32)
    folder.mkdir()
    manifest = folder / "manifest.json"
    manifest.write_text(
        '{"id":"' + folder.name + '","database":"' + DB + '"}', encoding="utf8"
    )
    (folder / "manifest.sha256").write_text(fingerprint(manifest), encoding="ascii")
    assert inspect_manifest(folder)["database"] == DB
    manifest.write_text("{}", encoding="utf8")
    with pytest.raises(ValueError, match="清单损坏"):
        inspect_manifest(folder)


@pytest.mark.parametrize("amount", ["116个", "1.16个", "-16个", "1,116个"])
def test_quantity_substring_is_not_a_reviewed_source_anchor(amount):
    record = _record("2026-01-01", "16个")
    quote = "青岚新增座位" + amount
    record.update(
        attribute="numeric_spec", quote=quote, source_text=quote, span=[0, len(quote)]
    )
    with pytest.raises(ValueError):
        timeline([record], "2026-12-24")
    correct = "青岚新增座位16个"
    record.update(quote=correct, source_text=correct, span=[0, len(correct)])
    assert timeline([record], "2026-12-24")[0]["state"] == "REVIEWED_LOCAL"
