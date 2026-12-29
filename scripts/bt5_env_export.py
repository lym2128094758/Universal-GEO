"""Produce compact, anonymous evidence from the historical six-engine replay."""

import argparse
import csv
import json
import re
from contextlib import ExitStack
from pathlib import Path


def export(source, out):
    out.mkdir(parents=True, exist_ok=True)
    info = json.loads((source / "env-summary.json").read_bytes())
    info.pop("pin")
    info.update(
        model="BGE-M3 ONNX int8 CPU",
        version_source="geo.build_lab.contracts.REVISION",
        integrity="local model and tokenizer pins checked",
    )
    (out / "env-summary.json").write_text(
        json.dumps(info, indent=2) + "\n", encoding="utf-8"
    )
    common = [
        "family",
        "role",
        "arm",
        "han",
        "used",
        "minimal_absent",
        "top_mask",
        "relevant",
        "first",
        "complete",
        "minimal",
        "minimal_fracture",
    ]
    for slices in (False, True):
        keys = (
            common
            + ("cutter width cutoff" if slices else "engine scenario budget").split()
        )
        name = "env-slices.csv" if slices else "env-grid.csv"
        folder = next(source.parent.glob("24_*")) if slices else source
        with ExitStack() as s:
            writers = {}
            for row in csv.DictReader(
                s.enter_context((folder / name).open(encoding="utf-8-sig", newline=""))
            ):
                engine = row.get("engine", "")
                if not (slices or re.fullmatch(r"GE-0[1-6]", engine)):
                    raise ValueError("unknown engine")
                target = "env-slices.csv" if slices else f"env-grid-{engine}.csv"
                if target not in writers:
                    stream = s.enter_context(
                        (out / target).open("w", encoding="utf-8", newline="")
                    )
                    w = writers[target] = csv.DictWriter(
                        stream, fieldnames=keys, lineterminator="\n"
                    )
                    w.writeheader()
                values = {k: row[k] for k in keys}
                if not all(
                    re.fullmatch(r"[A-Za-z0-9_-]*", value) for value in values.values()
                ):
                    raise ValueError("unexpected metadata")
                writers[target].writerow(values)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("source", type=Path)
    p.add_argument("output", type=Path)
    args = p.parse_args()
    export(args.source, args.output)
