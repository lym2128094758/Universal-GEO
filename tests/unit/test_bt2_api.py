"""Project only trusted, source-bound candidate bodies into the workbench."""

from copy import deepcopy

import pytest

from geo.studio import bt2_api
from geo.studio.engine_v4_api import diffs

SOURCE = "松江学院是一所铁路工程学校。青枫公园位于中山北路。古城公园位于东海路。"
QS = ["松江学院开设什么专业？", "青枫公园在哪里？"]


def prepare(**kwargs):
    body = bt2_api.preview(SOURCE, QS, article_id="本机样例", **kwargs)
    for row in body["candidates"]:
        row["diff"] = diffs(SOURCE, row["text"])
    return body


def test_component_chooser_only_accepts_strings_from_catalog():
    first = prepare()
    identifier = first["components"][0]["id"]
    assert bt2_api.component_ids([identifier]) == [identifier]
    for invalid in (
        identifier,
        [],
        [{"id": identifier, "qualification": 3}],
        [identifier, identifier],
        [identifier, "slot-1"],
    ):
        with pytest.raises(ValueError):
            bt2_api.component_ids(invalid)
    with pytest.raises(PermissionError):
        prepare(components=("C01-A-99999",))


def test_risk_and_client_tampering_cannot_expose_full_text():
    raw = prepare()
    shown = bt2_api.public_view(raw)
    assert shown["original"] == SOURCE
    assert shown["facts"]["facts"]
    assert shown["query_bindings"][1]["status"] == "complete"
    risk = [r for r in shown["candidates"] if r["restricted"]]
    assert risk and all(
        "text" not in r and "diff" not in r and "search" not in r for r in risk
    )
    eligible = next(
        r
        for r in raw["candidates"]
        if r["qualification"]["level"] == 3 and r["id"] != "noop"
    )
    edited = deepcopy(eligible)
    edited["text"] += "未登记承诺。"
    with pytest.raises(PermissionError):
        bt2_api.permit(raw, edited, "draft")
    assert "text" not in bt2_api.candidate_view(raw, edited)
    wrong = deepcopy(eligible)
    wrong["candidate"]["article_id"] = "别的文章"
    with pytest.raises(PermissionError):
        bt2_api.permit(raw, wrong, "handoff")


def test_graph_draft_and_export_scope():
    raw = prepare()
    shown = bt2_api.public_view(raw)
    assert any(r["draft"] for r in shown["candidates"])
    export = bt2_api.public_view(raw, metadata_only=True)
    assert (
        "components" not in export
        and "facts" not in export
        and "original" not in export
    )
    assert all(
        not set(r) & {"text", "diff", "proof", "instruction"}
        for r in export["candidates"]
    )
    assert raw["candidates"][0]["candidate"]["delivery_status"] == "UNAPPROVED"
    frozen = prepare(frozen=[(0, 3)])
    assert bt2_api.public_view(frozen)["components"] == []
    assert not any(r["draft"] for r in bt2_api.public_view(frozen)["candidates"])


def test_simulation_quotes_exactly_and_abstains_on_unproved():
    rows = bt2_api.simulated_answers(SOURCE, QS, article_id="本机样例")
    assert rows[0]["status"] == "abstain" and not rows[0]["citation"]
    answer = rows[1]
    assert answer["status"] == "quoted"
    cite = answer["citation"]
    assert (
        cite["slice"]
        and SOURCE[slice(*cite["span"])] == cite["quote"] == answer["answer"]
    )


def test_yesterdays_proof_cannot_create_draft():
    raw = prepare()
    original = next(r for r in raw["candidates"] if r["qualification"]["draft"])
    assert bt2_api.candidate_view(raw, original)["draft"]
    raw["proof_date"] = "2000-01-01"
    with pytest.raises(PermissionError):
        bt2_api.permit(raw, original, "draft")
    assert bt2_api.candidate_view(raw, original)["restricted"]
