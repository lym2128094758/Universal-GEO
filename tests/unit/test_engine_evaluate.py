"""Recompute the published comparisons in isolation, without private documents."""

import json
import shutil
from pathlib import Path

from scripts.engine_evaluate import analyze


def test_repeat_anonymous_evaluation(tmp_path):
    folder = Path(__file__).resolve().parents[2] / "research/review/engine03"
    for name in ("decisions.csv", "observations.csv", "candidates.csv"):
        shutil.copyfile(folder / name, tmp_path / name)
    stats = analyze(tmp_path)
    assert stats == json.loads((folder / "summary.json").read_text(encoding="utf8"))
    for name in (
        "paired.csv",
        "policy.csv",
        "panel.csv",
        "strata.csv",
        "contrasts.csv",
        "transfer.csv",
    ):
        assert (folder / name).read_text(encoding="utf8") == (
            tmp_path / name
        ).read_text(encoding="utf8")
