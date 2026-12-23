from collections import Counter
from pathlib import Path

import pytest

from geo.experiments.provenance import digest

SCRIPTS = Path(__file__).resolve().parents[2] / "scripts"


def test_extension_variants_preserve_fact_text_and_fail_closed_on_saturation(
    monkeypatch,
):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    import json

    from run_geo_exp002_extension import ARMS, LOCK, arm_inputs, load_corpus, primary

    corpus = load_corpus()
    lock = json.loads(LOCK.read_text(encoding="utf8"))
    assert digest(corpus) == lock["dataset_hash"].replace(" ", "")
    assert Counter(f["split"] for f in corpus.values()) == {"DEV": 3, "HOLDOUT": 3}
    for family in corpus.values():
        arms = arm_inputs(family)
        assert tuple(arms) == ARMS
        assert len(arms["ORIGINAL"]) == len(arms["LENGTH_CONTROL"])
        for fact in family["facts"].values():
            assert all(fact in text for text in arms.values())
            assert arms["DEDUP_COMBINATION"].count(fact) == 1
            assert arms["DIRECT_COMBINATION"].count(fact) == 3
        assert all(family["brand"] not in q["text"] for q in family["queries"].values())
    fixture = {
        "method": "rrf",
        "facts": {
            "metrics": {
                "fact_coverage_context_budget": {"value": 0},
                "fact_coverage": {"value": 1},
                "complete_answer": {"value": 1},
            }
        },
    }
    with pytest.raises(ValueError, match="No primary candidate"):
        primary([fixture, fixture])


def test_historical_bootstrap_preserves_pairing_and_refuses_variation_from_replicates(
    monkeypatch,
):
    monkeypatch.syspath_prepend(str(SCRIPTS))
    from recompute_geo_exp002_history import bootstrap

    a = {"G00": 0, "G10": 1, "G01": 0, "G11": 1}
    b = {"G00": 1, "G10": 0, "G01": 1, "G11": 0}
    result = bootstrap({"F1": [a, b], "F2": [b, a]})
    assert result["replications"] == 50_000
    assert result["G11_minus_G00"] == {"estimate": 0, "ci95": [0, 0]}
    assert result["interaction"] == {"estimate": 0, "ci95": [0, 0]}
