"""Keep retrieval observations separate from actual answer gains."""

import csv
import json
import sys
from collections import Counter, defaultdict
from pathlib import Path

from scripts.engine_v2_width import write


def recover(base, dest):
    file = base / "GEO-MODEL-002-R2-HOTFIX/13_检索评价/observations.csv"
    index = defaultdict(dict)
    with file.open(encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f))
    for r in rows:
        key = tuple(
            r[k]
            for k in (
                "pilot",
                "family",
                "query_id",
                "population",
                "ranker",
                "budget",
                "split",
            )
        )
        arm = (r["artifact"], r["arm"])
        if arm in index[key]:
            raise ValueError("duplicate")
        index[key][arm] = r
    groups = defaultdict(list)
    for key, arms in index.items():
        base_row = arms["delivered", "A"]
        for (artifact, arm), r in arms.items():
            if arm == "A":
                continue
            if (
                not r["necessary_fact_coverage"]
                or not base_row["necessary_fact_coverage"]
            ):
                continue
            groups[key[0], key[3], artifact, arm].append(
                (
                    key,
                    float(r["necessary_fact_coverage"])
                    - float(base_row["necessary_fact_coverage"]),
                    r["safety"],
                )
            )
    report = []
    for (pilot, population, artifact, arm), block in sorted(groups.items()):
        report.append(
            {
                "pilot": pilot,
                "population": population,
                "artifact": artifact,
                "arm": arm,
                "rows": len(block),
                "families": len({k[1] for k, _, _ in block}),
                "family_query": len({k[1:3] for k, _, _ in block}),
                "pos": sum(y > 0 for _, y, _ in block),
                "zero": sum(y == 0 for _, y, _ in block),
                "neg": sum(y < 0 for _, y, _ in block),
                "pass": sum(s == "PASS" for _, _, s in block),
                "answer_training": 0,
            }
        )
    write(dest / "history.csv", report)
    print(
        "observations,matched,keys,identities",
        len(rows),
        sum(z["rows"] for z in report),
        len(index),
        len({k[:4] for k in index}),
    )
    r = base / "GEO-ENGINE-V2/10_独立实验结果"
    panel = [
        z
        for f in sorted((r / "panel").glob("*.json"))
        for z in json.loads(f.read_bytes())
    ]
    assert (
        len(panel) == len({(z["family"], z["arm"], z["engine"]) for z in panel}) == 648
    )
    write(dest / "panel.csv", panel)
    counters = defaultdict(Counter)
    for f in (r / "cache").glob("*.json"):
        z = json.loads(f.read_bytes())
        counters[z["kind"]].update(
            n=1, seconds=z["elapsed"], tokens=z["usage"]["total_tokens"]
        )
    write(
        dest / "resources.csv", [{"kind": k, **v} for k, v in sorted(counters.items())]
    )
    print(counters)


if __name__ == "__main__":
    recover(*map(Path, sys.argv[1:]))
