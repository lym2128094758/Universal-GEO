"""Independent standard-library verification of 010B anonymous results."""

import csv
import json
from collections import Counter
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1] / "research/results/core-research010b"


def read(name):
    with (ROOT / name).open(encoding="utf8", newline="") as f:
        x = list(csv.DictReader(f, strict=True))
    assert all(None not in r and None not in r.values() for r in x)
    return x


def verify():
    rows = read("scores.csv")
    assert len(rows) == 720 and len({r["request"] for r in rows}) == 720
    assert Counter(r["arm"] for r in rows) == Counter({"B": 240, "S": 240, "N": 240})
    for r in rows:
        assert r["status"] in {"complete", "incomplete"}
        if r["status"] == "complete":
            assert int(r["tokens"]) > 0
            assert int(r["valid"]) in (0, 1) and int(r["strict"]) in (0, 1)
            assert int(r["strict"]) <= int(r["match"]) <= 1
            assert int(r["valid"]) <= int(r["citations"])
            assert float(r["chars"]) == float(r["word"]) * int(r["clean_chars"])
    effects = json.loads((ROOT / "family_effects.json").read_text(encoding="utf8"))
    assert effects["S"]["n"] == effects["N"]["n"] == 113
    for arm in "SN":
        fam = read(arm + "_families.csv")
        assert len(fam) == 113 and len({r["family"] for r in fam}) == 113
        vals = [float(r["delta"]) for r in fam]
        assert round(100 * mean(vals), 12) == round(effects[arm]["pp"], 12)
    print("010B independent check OK", effects)


if __name__ == "__main__":
    verify()
