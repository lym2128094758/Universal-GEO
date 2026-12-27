"""Replay formal applicability for all frozen complete MDN holdout families."""

import argparse
from collections import Counter
from pathlib import Path

from scripts.evaluate_competition141 import formal
from scripts.run_local_patch118 import read_jsonl
from scripts.run_pipeline099 import write


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("freeze", type=Path)
    parser.add_argument("mdn", type=Path)
    parser.add_argument("out", type=Path)
    args = parser.parse_args()
    targets = [
        row
        for row in read_jsonl(args.freeze / "full-article-targets.jsonl")
        if row["evaluation_split"] == "held_out"
    ]
    if len({row["family"] for row in targets}) != len(targets):
        raise ValueError("held-out full articles must have disjoint source families")
    args.out.mkdir(parents=True, exist_ok=True)
    observed = []
    for start in range(0, len(targets), 3):
        observations = formal(targets[start : start + 3], args.mdn)
        observed.extend(observations)
        write(args.out / "formal-census-private-local.json", observed)
        if len(observed) % 15 == 0 or len(observed) == len(targets):
            print(
                f"Checked {len(observed)}/{len(targets)} complete holdout families",
                flush=True,
            )
    if len(observed) != len(targets):
        raise ValueError("formal applicability audit omitted a frozen family")
    summary = {
        "source_corpus": "frozen complete MDN holdout",
        "number_of_independent_families": len(observed),
        "heading_gap_families": sum(row["heading_gap"] for row in observed),
        "status_counts": {
            arm: dict(Counter(row["runs"][arm]["status"] for row in observed))
            for arm in ("A3", "A5")
        },
        "mode": "isolated formal Studio applicability, no citation generation",
        "new_published_articles": 0,
    }
    write(args.out / "aggregate.json", summary)
    print(summary)


if __name__ == "__main__":
    main()
