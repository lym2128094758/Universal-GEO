"""Run scan OCR with real local tools and an isolated Studio database."""

import os
import shutil
import subprocess
from pathlib import Path

import pytest
from studio_draft30_browser import isolated_studio

from geo.studio import models8
from geo.studio.store import Store
from scripts.probe_scan61 import SAMPLES, image, image_pdf


def test_scan_page_source_and_review_in_chromium(db, tmp_path, monkeypatch):
    if not shutil.which("pdftoppm") or not set(SAMPLES) <= set(models8._languages()):
        pytest.skip("Local Poppler and English/Chinese Windows OCR are required")
    fixture = tmp_path / "synthetic.pdf"
    fixture.write_bytes(image_pdf([image(text, lang) for lang, text in SAMPLES.items()]))
    with isolated_studio(db, tmp_path, monkeypatch) as origin:
        subprocess.run(
            [
                os.environ["GEO_BROWSER_NODE"],
                "scripts/studio_scan62.cjs",
                origin,
                str(fixture),
                os.environ["GEO_BROWSER_EVIDENCE"],
            ],
            timeout=90,
            check=True,
        )
        store = Store(db)
        assert not store.read("研究草稿", "article")
        assert not store.read("研究草稿", "draft")
        assert not (Path(tmp_path) / "objects").exists()
