"""Chromium acceptance of a two-run, three-version table and annotation chain."""

import json
import os
import subprocess
from pathlib import Path

from studio_draft30_browser import isolated_studio
from test_table_note092_pg import NAME, NOTE, NOTE_QUERY, OLD_TABLE, specimen

from geo.studio.store import Store


def test_parameter_note_two_human_reviews_in_chromium(db, tmp_path, monkeypatch):
    with isolated_studio(db, tmp_path, monkeypatch) as origin:
        store = Store(db)
        space = "研究草稿"
        article, facts = specimen()
        store.save(space, "article", NAME, article)
        for fact in facts:
            store.save(space, "knowledge", fact["id"], fact)
        outcome = subprocess.run(
            [
                os.environ["GEO_BROWSER_NODE"],
                "scripts/studio_table_note092.cjs",
                origin,
                NAME,
                NOTE_QUERY,
                NOTE,
            ],
            timeout=75,
            check=True,
            stdout=subprocess.PIPE,
            encoding="utf8",
        )
        result = json.loads(outcome.stdout)
        versions = store.read(space, "article", NAME, history=True)
        assert [row["revision"] for row in versions] == [3, 2, 1]
        annotated, table, original = (row["body"] for row in versions)
        assert original == article
        assert "注：" + NOTE in annotated["text"]
        assert "注：" + NOTE not in table["text"]
        assert annotated["text"].replace("\n\n注：" + NOTE, "") == table["text"]
        assert all(OLD_TABLE in row["body"]["text"] for row in versions)
        for actual in (annotated, table):
            (stored,) = store.read(space, "flow_run", actual["execution_id"])
            assert stored["body"]["rounds"][0]["verdict"] == "PASS"
        assert result["accepted_revisions"] == [2, 3] and result["history_reopened"]
        if output := os.getenv("GEO_TABLE092_BROWSER"):
            Path(output).write_text(
                json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
            )
