"""Negative controls for the dependency-free public cross-check."""

import json
import subprocess
import sys

import pytest

from scripts import geo007_verify as v


def test_review_from_bare_python_with_isolated_imports(tmp_path):
    result = subprocess.run(
        [sys.executable, "-I", "-S", "-B", str(v.ROOT / "scripts/geo007_verify.py")],
        cwd=tmp_path,
        check=True,
        capture_output=True,
        text=True,
    )
    status = json.loads(result.stdout.splitlines()[-1])
    assert status["historical_distinct_parent_inputs"] == 1
    assert (
        status["new_slots"]
        == status["new_distinct_parent_inputs"]
        == status["new_attempts"]
        == 0
    )
    assert status["real_review"] == "UNKNOWN" and status["causal"] == "NOT_RUN"


@pytest.mark.parametrize(
    "drift",
    [
        "tie",
        "sample",
        "admission",
        "cost",
        "attempt",
        "fallback",
        "invented_effect",
        "too_narrow",
    ],
)
def test_unmeasured_exposures_cannot_be_converted_to_evidence(drift):
    stage = v.table("paired_families.csv")
    summary = v.obj("paired_summary.json")
    test = summary["contrasts"]["opportunity"]["lead_minus_original"]["strict"]
    if drift == "tie":
        test["ties"] = 160
    if drift == "sample":
        stage[0]["sampled"] = "1"
    if drift == "admission":
        stage[-1]["qualified"] = "2"
    if drift == "cost":
        summary["tokens"] = True
    if drift == "attempt":
        summary["new_attempts"] = 1
    if drift == "fallback":
        summary["fallback_observations"] = 160
    if drift == "invented_effect":
        test["mean_delta"] = "0"
    if drift == "too_narrow":
        summary["contrasts"]["all_potential"]["lead_minus_index"]["strict"][
            "net_count_bounds"
        ] = [0, 0]
    with pytest.raises(ValueError):
        v.check_empty(stage, [], [], summary)


def test_reconstruction_is_read_only_on_drift_and_partial_batches(
    tmp_path, monkeypatch
):
    monkeypatch.setattr(v, "OUT", tmp_path)
    path = tmp_path / "demo_status.json"
    path.write_text('{"count":1}', encoding="utf8")
    before = path.read_bytes()
    v.verify_reconstruction("demo", {"status.json": {"count": 1}})
    for altered in ({"status.json": {"count": True}}, {}, {"other.csv": []}):
        with pytest.raises(ValueError):
            v.verify_reconstruction("demo", altered)
    assert path.read_bytes() == before and list(tmp_path.iterdir()) == [path]


def test_empty_review_cannot_impute_an_agreement_rate(monkeypatch):
    load = v.obj

    def altered(name):
        data = load(name)
        if name == "blind_status.json":
            data["groups"]["historical_mismatch"]["fields"]["answer_correct"][
                "raw_agreement"
            ] = 1
        return data

    monkeypatch.setattr(v, "obj", altered)
    with pytest.raises(ValueError, match="invented"):
        v.check_review()


def test_readers_reject_repeated_and_truncated_fields(tmp_path, monkeypatch):
    monkeypatch.setattr(v, "OUT", tmp_path)
    for name, body in (
        ("x.csv", "a,a\n1,2\n"),
        ("x.csv", "a,b\n1\n"),
        ("x.json", '{"counts":1,"counts":2}'),
    ):
        (tmp_path / name).write_text(body, encoding="utf8")
        with pytest.raises(ValueError):
            (v.obj if name.endswith(".json") else v.table)(name)
