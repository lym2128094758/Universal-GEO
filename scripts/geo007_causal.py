"""Verify the fictional design against the published cells, without inference."""

import argparse
import csv
import json
from pathlib import Path

from geo.experiments.geo007_causal import (
    canonical,
    check,
    design,
    summarize,
    toy_evidence,
    validate_grid,
)

OUT = Path(__file__).resolve().parents[1] / "research/results/core-research007"


def unique(pairs):
    check(len(dict(pairs)) == len(pairs), "duplicate summary key")
    return dict(pairs)


def verify_projection(cells, report, table, result):
    with cells.open(encoding="utf-8-sig", newline="") as f:
        reader = csv.DictReader(f)
        check(
            reader.fieldnames == list(table[0])
            and list(reader) == [{k: str(v) for k, v in row.items()} for row in table],
            "cell projection",
        )
    stored = json.loads(
        report.read_text(encoding="utf-8-sig"), object_pairs_hook=unique
    )
    check(canonical(stored) == canonical(result), "summary projection")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--export-toy",
        action="store_true",
        help="write only the fixed fictional exercise",
    )
    args = parser.parse_args()
    table = validate_grid(design(), toy_evidence())
    result = summarize(table)
    cells = OUT / "causal_cells.csv"
    report = OUT / "causal_validation.json"
    check(
        OUT.resolve() == OUT and not cells.is_symlink() and not report.is_symlink(),
        "linked fixture path",
    )
    if args.export_toy:
        OUT.mkdir(parents=True, exist_ok=True)
        with cells.open("w", encoding="utf8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(table[0]), lineterminator="\n")
            writer.writeheader()
            writer.writerows(table)
        report.write_text(
            json.dumps(result, indent=2) + "\n", encoding="utf8", newline="\n"
        )
    verify_projection(cells, report, table, result)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
