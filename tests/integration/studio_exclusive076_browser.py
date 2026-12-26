"""Exercise explicit exclusive source intake and approval using Chromium."""

import os
import subprocess

from studio_draft30_browser import isolated_studio
from test_exclusive076_pg import FACT, METRIC, OWNER, TARGET
from test_recall17_pg import TAIL
from test_scope_operations068_pg import EXTRA

from geo.studio.store import Store


def test_exclusive_fact_intake_and_approval(db, tmp_path, monkeypatch):
    with isolated_studio(db, tmp_path, monkeypatch) as origin:
        space, name = "研究草稿", "档案馆指南"
        store = Store(db)
        original = "# 馆藏查阅手册\n\n" + TARGET + TAIL + EXTRA
        store.save(
            space,
            "article",
            name,
            {
                "name": name,
                "text": original,
                "query": METRIC + "多少？",
                "format": "markdown",
                "frozen": [],
            },
        )
        subprocess.run(
            [
                os.environ["GEO_BROWSER_NODE"],
                "scripts/studio_exclusive076.cjs",
                origin,
                os.environ["GEO_BROWSER_EVIDENCE"],
                name,
                OWNER,
                FACT,
                os.getenv("GEO_DOCUMENT_BROWSER_ALGORITHM", ""),
            ],
            timeout=60,
            check=True,
        )
        facts = store.read(space, "knowledge")
        assert len(facts) == 1 and facts[0]["body"]["exclusive"] is True
        assert facts[0]["body"]["source_text"] == FACT
        current, first = store.read(space, "article", name, history=True)
        assert first["body"]["text"] == original
        assert current["body"]["text"] == original.replace(
            TARGET, TARGET + "\n\n" + FACT
        )
        (run,) = store.read(space, "flow_run")
        assert run["body"]["rounds"][0]["prerequisite"]["status"] == "BOUND"
