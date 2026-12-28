import json
from pathlib import Path

from scripts.v4_baseline import audit


def test_v4_reference_recomputed():
    expected = json.loads(
        Path("research/review/engine-v4/baseline.json").read_text(encoding="utf-8-sig")
    )
    assert audit() == expected
    assert expected["funnel"]["joint"] == 21
    assert expected["qwen25_15b"]["win"] == 15
    assert expected["original_human_votes"] == 0
