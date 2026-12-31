"""Regression checks for the public correction and bounded article edits."""

from dataclasses import replace

import pytest

from scripts import geo011_dataset as data
from scripts import geo011_ops as ops
from scripts import geo011_train as train
from scripts import geo011_verify as audit
from scripts.geo011_replay import direct, quality

TEXT = "青松馆（Pine House）是2020年仅向会员开放的展馆。青松馆位于南园。松林镇是独立的社区。"


@pytest.mark.parametrize("op", list(ops.PARENTS))
def test_bound_edits(op):
    for version in ("v1", "v2", "v4", "v5"):
        f, t = ops.propose(TEXT, ops.bind(TEXT), op, version)
        if version == "v5" and op == "A":
            assert t is None
            continue
        assert f.times and f.limits and ops.prove(TEXT, f, t, op, version)
        assert not ops.prove(TEXT, replace(f, rel="不属于"), t, op, version)
        assert not ops.prove(TEXT, f, t, op, "v99")
        for a, b in (
            ("青松馆", "青杉馆"),
            ("2020", "2021"),
            ("仅", "不"),
            ("是", "曾是"),
            ("南园", "北园"),
        ):
            assert not ops.prove(TEXT, f, t.replace(a, b, 1), op, version)


def test_internal_and_alias_boundaries():
    facts = ops.bind(TEXT)
    f, t = ops.propose(TEXT, facts, "D", "v3")
    assert f.start and ops.prove(TEXT, f, t, "D", "v3")
    assert not ops.prove(TEXT, f, t + "。", "D", "v3")
    assert ops.alias(facts[0]) == "Pine House"
    f, t = ops.propose(TEXT, facts, "I", "v5")
    assert not ops.prove(TEXT, f, t.replace("Pine House", "House"), "I", "v5")
    assert direct(TEXT, t, f, "I", "v5", [TEXT]) == "0"
    assert direct(TEXT, t, f, "I", "v5", [t]) == "1"
    f, t = ops.propose(TEXT, facts, "I", "v1")
    assert quality(TEXT, t, f, "I", "v1") == "UNVERIFIED_TERM"
    assert not ops.bind("该馆不是博物馆。")
    assert not ops.bind("青松馆（Pine House是展馆。")
    assert ops.propose(TEXT + TEXT, ops.bind(TEXT + TEXT), "I", "v5") == (None, None)


def test_no_identity_or_outcome_features():
    x = train.features("甲乙丙", ["甲乙", "丙"], 4)
    assert x["first_cover"] == x["all_cover"] == 0.5
    r = x | {"arm": "B"}
    assert len(train.vector(r)) == 35
    for name in (
        "target",
        "target_in",
        "family",
        "strict",
        "answer",
        "reference",
        "quote",
        "request",
    ):
        assert train.vector(r) == train.vector(r | {name: 12345})
    assert train.fit([[1], [2]], [1, 1], [[3]]) == ("MEAN_ONLY", [1.0])


def test_endpoint_separation():
    assert not list(data.examples("citation"))
    rows = list(data.examples("coverage"))
    assert len(rows) == 22 and len({r["group"] for r in rows}) == 2
    assert all(set(r["x"]) == set(data.FEATURES) | {"parent", "version"} for r in rows)
    assert not any(r["y"] > 0 for r in rows)
    with pytest.raises(ValueError):
        list(data.examples("strict"))


def test_public_fit_and_audit():
    train.run()
    audit.verify()


@pytest.mark.parametrize(
    "name,column,value",
    [
        ("oof.csv", "fold", "99"),
        ("matrix.csv", "citation_gain", "1"),
        ("matrix.csv", "input_changed", "0"),
        ("features.csv", "target", "1"),
    ],
)
def test_audit_rejects_drift(monkeypatch, name, column, value):
    read = audit.read

    def altered(path):
        rows = read(path)
        if path.name == name:
            rows[0][column] = value
        return rows

    monkeypatch.setattr(audit, "read", altered)
    with pytest.raises(ValueError):
        audit.verify()
