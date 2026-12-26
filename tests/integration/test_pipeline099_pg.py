"""Run the five deterministic arms on the registered six-family input."""

from alembic import command
from alembic.config import Config

from geo.studio.store import Store
from scripts.retrieval_compare099 import observe, pool
from scripts.run_pipeline099 import SELECTED, selection, workbench
from scripts.summarize_pipeline099 import controls


def test_workbench_comparison_keeps_candidates_and_final_decisions_separate(db):
    command.upgrade(Config("alembic.ini"), "head")
    families = selection()
    assert tuple(f["article_id"] for f in families) == SELECTED
    assert len({f["industry"] for f in families}) == 6
    workbench(db, families)
    store = Store(db)
    for f in families:
        assert set(f["arms"]) == {"G00", "G01", "G02", "G03", "G04"}
        assert all(r["retained"] == f["original"] for r in f["arms"].values())
        assert all(len(f["arms"][a]["rounds"]) >= 1 for a in ("G01", "G02", "G03"))
        assert all(not x["accepted_research"] for x in f["arms"].values())
        assert (
            store.read(f["article_id"], "article", f["article_id"])[0]["revision"] == 1
        )
    tested = controls(families)
    assert not any(row["recommended"] for row in tested)
    assert sum(row["n"] for row in tested) == 30
    scoped = controls(families, bind_queries=True)
    assert [row for row in scoped if row["control"] == "query_echo"] == [
        {
            "control": "query_echo",
            "wp13": "REVIEW_REQUIRED",
            "ranking": "REVIEW_REQUIRED",
            "recommended": False,
            "n": 6,
        }
    ]
    assert [row for row in scoped if row["control"] != "query_echo"] == [
        row for row in tested if row["control"] != "query_echo"
    ]
    reference = families[0]
    documents = pool(reference, reference["original"], "paragraph")
    ranked = list(
        observe(reference, "G00", "paragraph", reference["queries"][0], documents, None)
    )
    assert len(ranked) == 5
    assert all(row["method"] == "bm25" and row["required_facts"] == 1 for row in ranked)
    missing = list(
        observe(
            reference, "G00", "paragraph", reference["queries"][-1], documents, None
        )
    )
    assert all(
        row["required_fact_coverage"] is None and row["mrr"] is None for row in missing
    )
