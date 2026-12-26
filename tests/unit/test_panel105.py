"""Check the frozen panel boundaries and the independent review handoff."""

import pytest

from geo.build_strategy import fingerprint
from scripts.run_panel105 import PANEL, panel
from scripts.run_pipeline099 import SELECTED, selection
from scripts.summarize_panel105 import blind_review


def test_balanced_frozen_panel_preserves_source_and_input_hashes():
    cases, manifest = panel()
    assert tuple(row["article_id"] for row in cases) == PANEL
    assert len(cases) == 12 and not set(PANEL) & set(SELECTED)
    by_industry = {}
    for run, entry in zip(cases, manifest["cases"], strict=True):
        by_industry.setdefault(entry["industry"], set()).add(entry["stratum"])
        assert entry["queries"] == 9
        assert entry["experimental_input_sha256"] == fingerprint(run["original"])
        assert entry["source_sha256"] == run["frozen_source_sha256"]
        assert len(entry["competitors"]) == 2
    assert len(by_industry) == 6
    assert all(
        labels == {"standard_page", "table_page"} for labels in by_industry.values()
    )
    with pytest.raises(ValueError, match="frozen test"):
        selection(("ED01",))


def test_blind_review_holds_different_assignments_separately():
    case = {
        "article_id": PANEL[0],
        "original": "源稿",
        "queries": [{"question": "怎样预约？"}],
        "arms": {
            "G05": {"status": "GENERATED", "candidate": "完成的稿件"},
            "G06": {"status": "UNFINISHED", "candidate": "截断稿"},
            "G07": {"status": "NOT_RUN"},
        },
    }
    assignments, key = blind_review([case])
    [review], [answer] = assignments, key
    assert review["review_id"] == answer["review_id"]
    assert review[answer["candidate_side"]] == "完成的稿件"
    assert review["human_labels"] is None
    assert not {"arm", "family", "candidate_side"} & review.keys()
    assert answer["arm"] == "G05"
