"""Reconstruct the pre-V4 reference from immutable public observations."""

import json
from pathlib import Path

from geo.build_lab.mvp_engine import PROFILES
from geo.studio.engine_v3_lab import registry
from scripts.bt_history import table
from scripts.bt_portable import verify


def audit(root=Path("research/review")):
    src = root / "breakthrough001"
    result = verify(src)
    counts = table(src / "candidates.csv")
    conflicts = table(src / "conflicts.csv")
    history = table(root / "engine-v3-c/history.csv")
    proof = json.loads((src / "review-proof.json").read_text(encoding="utf8"))
    cases = table(src / "families.csv")
    cards, _ = registry()
    metrics = {
        "wp13": sum(int(r["wp"]) for r in counts),
        "structure": sum(int(r["proof"]) for r in counts),
        "families": len(cases),
        "edited": sum(r["reason"] == "edit" for r in cases),
        "uncertain_review": sum(
            r["label"] == "uncertain" and r["operation"] == "REVIEW" for r in conflicts
        ),
        "danger_block": sum(
            r["label"] == "danger" and r["operation"] == "BLOCK" for r in conflicts
        ),
        "reviews": proof["groups"],
        "original_human_votes": proof["ratings"],
        "retrieval_rows": sum(int(r["rows"]) for r in history),
        "retrieval_zero": sum(int(r["zero"]) for r in history),
        "strategies": len(cards),
        "atoms": sum(len(c["atoms"]) for c in cards.values()),
        "engines": len(PROFILES),
    }
    if list(metrics.values()) != [
        382,
        943,
        180,
        5,
        150,
        300,
        109,
        0,
        56610,
        54479,
        18,
        62,
        6,
    ]:
        raise ValueError(metrics)
    if result["qwen25_15b"]["p"] != 0.007537841796875:
        raise ValueError("unexpected paired outcome")
    return result | metrics


if __name__ == "__main__":
    print(json.dumps(audit(), ensure_ascii=False, indent=2))
