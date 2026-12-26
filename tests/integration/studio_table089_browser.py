"""Review a parameter-table projection in Chromium with an isolated database."""

import json
import os
import subprocess
from pathlib import Path

from studio_draft30_browser import isolated_studio
from test_recall17_pg import grant
from test_table_write088_pg import NAME, OLD_TABLE, OWNER, QUERY

from geo.studio.store import Store
from scripts.probe_table087 import ORIGINAL, PARAGRAPH, QUOTES


def test_parameter_source_rows_stay_bound_in_browser(db, tmp_path, monkeypatch):
    with isolated_studio(db, tmp_path, monkeypatch) as origin:
        store = Store(db)
        space = "研究草稿"
        original = (
            ORIGINAL.replace("维护指南", "维护与功率对比 🧪") + "\n\n" + OLD_TABLE
        )
        body = {
            "name": NAME,
            "text": original,
            "query": QUERY,
            "format": "markdown",
            "frozen": [[original.index(OLD_TABLE), len(original)]],
        }
        store.save(space, "article", NAME, body)
        summary = "青栈设备参数对比：" + PARAGRAPH
        records = [
            grant(("numeric_spec", owner, quote.removeprefix(owner), quote))
            for owner, quote in zip(OWNER, QUOTES, strict=True)
        ]
        records.append(
            grant(("tier_AB_unique_fact", "青栈设备", summary, summary))
            | {"exclusive": True}
        )
        for fact in records:
            store.save(
                space,
                "knowledge",
                fact["id"],
                fact | {"source": "合成设备手册", "version": "rated-v1"},
            )
        outcome = subprocess.run(
            [os.environ["GEO_BROWSER_NODE"], "scripts/studio_table089.cjs", origin, NAME],
            timeout=60,
            check=True,
            stdout=subprocess.PIPE,
            encoding="utf8",
        )
        result = json.loads(outcome.stdout)
        (record,) = store.read(space, "flow_run")
        run = record["body"]
        (step,) = run["rounds"]
        current, previous = store.read(space, "article", NAME, history=True)
        assert (previous["revision"], current["revision"]) == (1, 2)
        assert previous["body"]["text"] == original
        assert current["body"]["text"] == step["text"] and OLD_TABLE in step["text"]
        assert result["ranges"] == step["postcheck"]["source_spans"]
        assert result["row_count"] == len(QUOTES) and run["best"] == 0
        if target := os.getenv("GEO_TABLE089_EVIDENCE"):
            Path(target).write_text(
                json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
            )
