"""Pre-retrieval edit features only. Group all versions and questions by family."""

import csv
from pathlib import Path

MATRIX = (
    Path(__file__).resolve().parents[1] / "research/results/core-research011/matrix.csv"
)
FEATURES = ("article_len", "sentence_len", "limits", "times", "cost")
PROXIES = {"coverage": "proxy_cover", "presence": "proxy_presence"}


def examples(endpoint, arm="B"):
    if arm not in {"A", "B"} or endpoint not in {*PROXIES, "citation"}:
        raise ValueError("unknown endpoint or arm")
    seen = set()
    with MATRIX.open(encoding="utf-8-sig", newline="") as f:
        for row in csv.DictReader(f, strict=True):
            if row["quality"] != "PASS" or row["arm"] != arm:
                continue
            if row["citation_gain"] != "UNKNOWN":
                raise ValueError("011 has no authorized paired citation measurements")
            if endpoint == "citation":
                continue
            key = row["family"], row["body_id"], row["q"]
            if key in seen:
                continue
            seen.add(key)
            yield {
                "group": key[0],
                "pair": key[1:],
                "x": {k: int(row[k]) for k in FEATURES}
                | {"parent": row["parent"], "version": row["version"]},
                "endpoint": PROXIES[endpoint],
                "y": float(row[PROXIES[endpoint]]),
            }
