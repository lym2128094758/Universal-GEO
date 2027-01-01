"""GEO-012 dependency closure, shadow isolation and anonymous recount."""

from dataclasses import replace

import pytest

from scripts import geo012_graph as dep
from scripts import geo012_ops as edits
from scripts import geo012_verify as audit
from scripts.geo012_adversarial import cases


def test_original_cohort_and_no_reinstatement():
    table, only, focus, retained = audit.original()
    assert len(only) == 323 and len(focus) == 46 and not focus.intersection(retained)
    assert sum(table[z]["family"] in focus for z in only) == 253
    rows = audit.read(audit.D / "audit.csv")
    assert {audit.key(r) for r in rows} == only
    assert all(r["gate"] == "0" for r in rows)
    assert sum(r["shadow"] == "PASS" for r in rows) == 102


def test_closure_and_alias_chain():
    source = "松泉艺术馆简称泉艺馆。泉艺馆位于西区。它有30个座位。"
    g = dep.graph(source)
    assert [n.status for n in g] == ["EXPLICIT", "ALIAS", "LINKED"]
    assert len({n.owner for n in g}) == 1
    assert dep.closure(g, 1, 1) == (0, 2)
    assert dep.independent(g, 0, 1) == "OPEN_EDGE"
    assert dep.scope_change(source, source.replace("。它", "。\n它")) == "BROKEN_EDGE"
    assert dep.scope_change(source, source.replace("30", "31")) == "QUALIFIER_OR_VALUE"


def test_multiple_owners_and_homonyms_abstain():
    for s in (
        "松泉馆位于西区。宁河馆位于北区。它是展馆。",
        "南山是地名。南山是刊名。",
        "青河馆简称河馆。北河馆简称河馆。河馆位于东区。",
    ):
        assert dep.graph(s)[-1].status == "AMBIGUOUS"


@pytest.mark.parametrize("op", list(audit.OPS))
def test_reverse_does_not_establish_approval(op):
    s = "枫山馆（Maple Hall）是2021年仅向会员开放的场馆。它位于林区。山林镇是社区。"
    g = dep.graph(s)
    p = edits.Plan(op, 0, 0, 1, "block")
    t, _ = edits.render(s, g, p)
    assert edits.inverse(s, t, p, g)
    assert edits.verify(s, t, p) == "PASS"
    assert edits.verify(s, t, replace(p, hi=0)) == "OPEN_EDGE"
    for a, b in (
        ("2021", "2019"),
        ("仅", "不"),
        ("会员", "学生"),
        ("枫山馆", "青山馆"),
        ("它位于林区。", ""),
    ):
        assert edits.verify(s, t.replace(a, b, 1), p) != "PASS"


def test_structural_tie_is_not_competition():
    a = {"body": "C1", "parent": "0002", "structure": "S1"}
    b = {"body": "C2", "parent": "0005", "structure": "S1"}
    assert not audit.compete([a, b])
    assert audit.compete([a, b | {"structure": "S2"}])
    assert not audit.compete([a, b | {"body": "C1", "structure": "S2"}])


def test_synthetic_failure_is_visible():
    rows = cases()
    assert [{k: str(v) for k, v in r.items()} for r in rows] == audit.read(
        audit.D / "synthetic.csv"
    )
    assert [r["case"] for r in rows if not r["match"]] == ["notice_compact_intact"]
    assert all(r["observed"] != "PASS" for r in rows if r["expected"] == "REJECT")


@pytest.mark.parametrize(
    "filename,column,value",
    [
        ("offers.csv", "gate", "1"),
        ("graph.csv", "hi", "9999"),
        ("audit.csv", "semantic_gold", "1"),
        ("replay.csv", "citation_gain", "0"),
        ("mutations.csv", "detected", "0"),
        ("alerts.csv", "region", "INSIDE"),
    ],
)
def test_tampering_is_rejected(monkeypatch, filename, column, value):
    read = audit.read

    def changed(path):
        items = read(path)
        if path.name == filename:
            items[0][column] = value
        return items

    monkeypatch.setattr(audit, "read", changed)
    with pytest.raises(ValueError):
        audit.verify()


def test_public_recount():
    audit.verify()
