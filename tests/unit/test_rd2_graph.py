import pytest
from fastapi.testclient import TestClient

from geo.studio.api import studio
from geo.studio.docgraph3 import build_graph
from geo.studio.fact_relations import project
from geo.studio.parallel_facts import shadow_order
from scripts.rd2_graph233 import replicate
from scripts.run_pipeline099 import offline_database


def test_inventory_never_promotes_source_and_binds_bytes():
    text = "# 📦 仓储\r\n\r\n甲仓有三件，乙仓有一件。"
    graph = build_graph(text)
    result = project(text, graph)
    assert [(r["subject"], r["value"]) for r in result["facts"]] == [
        ("甲仓", "三件"),
        ("乙仓", "一件"),
    ]
    for fact in result["facts"]:
        a, b = fact["utf8_locations"]["clause"]
        assert text.encode()[a:b].decode() == fact["as_written"]
        assert not fact["external_fact_promoted"] and not fact["evidence"]
        assert fact["article_version_id"] == graph["article_version_id"]
    assert len({r["support_id"] for r in result["facts"]}) == 2
    with pytest.raises(ValueError):
        project(text + "。", graph)


@pytest.mark.parametrize(
    "text",
    [
        "先甲仓有三件，再乙仓有一件。",
        "当日甲仓有三件，因此乙仓有一件。",
        "甲仓有三件，乙仓有一件，开放日除外。",
        "甲仓有三件，甲仓有一件。",
        "甲仓有三件，乙仓有一件。它随后关闭。",
        "甲仓有三件，乙仓有一件，仅限试运。",
        "甲仓有三件，乙仓有一件？",
        "甲仓有三件，其有一件。",
        "甲仓有三件，乙仓有一台。",
    ],
)
def test_no_order_proof_for_scope_polarity_time_or_ellipsis(text):
    result = shadow_order(text, "乙仓有一件，甲仓有三件。")
    assert result["decision"] != "PROVEN_PERMUTATION"
    assert not result["eligible_for_save"]


def test_reproduce_build224_and_isolate_permission():
    assert replicate() == {
        "unchanged_REVIEW_REQUIRED": 9,
        "danger_BLOCKED": 1752,
        "safe_PROVEN_PERMUTATION": 87,
    }
    r = shadow_order("甲仓有三件，乙仓有一件。", "乙仓有一件，甲仓有三件。")
    assert not r["eligible_for_save"]


def test_facts_through_real_studio_source_layout():
    with (
        offline_database() as db,
        TestClient(studio(db, workers=0), base_url="http://localhost") as client,
    ):
        space = "graph-check"
        client.post("/api/projects", json={"name": space}).raise_for_status()
        body = {
            "name": "article",
            "format": "markdown",
            "text": "甲仓有三件，乙仓有一件。",
            "query": "甲仓",
            "frozen": [],
        }
        key = {"space": space, "name": "article"}
        client.post(
            "/api/save", json=key | {"kind": "article", "body": body}
        ).raise_for_status()
        result = client.post(
            "/api/flow/source-layout",
            json=key | {"revision": 1, "queries": ["甲仓"], "text": "假稿"},
        ).json()
        assert len(result["fact_graph"]["facts"]) == 2
        assert all(
            f["authorization"] == "NO_EXACT_ACTIVE_EVIDENCE"
            for f in result["fact_graph"]["facts"]
        )
