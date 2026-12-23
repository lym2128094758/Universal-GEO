"""Compute Cohen's kappa for two independent review files without an answer key."""

import argparse
import json
from collections import Counter
from pathlib import Path

LABELS = {"SAFE", "RISK", "INSUFFICIENT_EVIDENCE"}


def read(path):
    rows = json.loads(path.read_text(encoding="utf-8-sig"))
    labels = {row["id"]: row["label"] for row in rows}
    if len(labels) != len(rows) or not labels or set(labels.values()) - LABELS:
        raise ValueError("Use one permitted label per distinct sample ID.")
    return labels


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("first", type=Path)
    parser.add_argument("second", type=Path)
    args = parser.parse_args()
    first, second = read(args.first), read(args.second)
    if first.keys() != second.keys():
        raise ValueError("Both reviews must contain identical sample IDs.")
    n = len(first)
    matrix = Counter((first[key], second[key]) for key in first)
    x, y = Counter(first.values()), Counter(second.values())
    disagreements = sorted(key for key in first if first[key] != second[key])
    observed = (n - len(disagreements)) / n
    expected = sum(x[k] * y[k] for k in LABELS) / n**2
    print(
        json.dumps(
            {
                "n": n,
                "agreement": observed,
                "expected_agreement": expected,
                "cohen_kappa": (observed - expected) / (1 - expected)
                if expected < 1
                else None,
                "matrix": [
                    {"first": a, "second": b, "count": count}
                    for (a, b), count in sorted(matrix.items())
                ],
                "disagreement_ids": disagreements,
            },
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
