"""Live local retrieval from the workbench into the saved run record."""

import os
import subprocess
from pathlib import Path

from studio_draft30_browser import isolated_studio

from geo.studio.store import Store


def test_retrieval_panel_roundtrip(db, tmp_path, monkeypatch):
    with isolated_studio(db, tmp_path, monkeypatch) as origin:
        shop = Store(db)
        space = "研究草稿"
        source = Path("configs/studio_flow_sample.md").read_text(encoding="utf8")
        for name, text in [
            ("固定对照馆", source),
            ("另一份馆规", "市图书馆另设线上预约。"),
        ]:
            shop.save(
                space,
                "article",
                name,
                {
                    "name": name,
                    "text": text,
                    "query": "自习室预约",
                    "format": "markdown",
                    "frozen": [],
                },
            )
        subprocess.run(
            [
                os.environ["GEO_BROWSER_NODE"],
                "scripts/studio_retrieval075.cjs",
                origin,
                os.environ["GEO_BROWSER_EVIDENCE"],
            ],
            timeout=85,
            check=True,
        )
        (study,) = shop.read(space, "retrieval_study")
        (saved,) = shop.read(space, "flow_run")
        assert (
            study["body"]["execution_id"] == saved["name"]
            and study["body"]["round"] == 0
        )
        assert study["body"]["delta_context_budget"]["bm25"]["120"] == 0
        assert study["body"]["causal_gain"] is None
