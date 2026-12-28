"""Sensitivity to failed answers. Preserve original protocol and report exclusions."""

import sys
from pathlib import Path

from sklearn.model_selection import GroupKFold

from scripts.engine_v2_width import write
from scripts.engine_v3_models import assess, rank, snapshot, train


def run(root, out):
    rows, _ = snapshot(root)
    baseline = {r["family"]: r for r in rows if r["arm"] == "A0"}
    valid = [r for r in rows if r["parsed"] and baseline[r["family"]]["parsed"]]
    predictions = []
    for tr, te in GroupKFold(5).split(valid, groups=[r["family"] for r in valid]):
        predictions.extend(train(valid, tr, te)[0])
    write(out / "parsed-metrics.csv", assess(predictions))
    write(out / "parsed-ranking.csv", rank(predictions))
    independent = []
    for k in sorted(baseline):
        group = [r for r in rows if r["family"] == k]
        for policy, fn in [
            ("short", lambda x: x["arm"] == "A3"),
            ("v2_rule", lambda x: x["rule"]),
            ("observed_best", lambda x: x["y"]),
        ]:
            z = max(group, key=fn)
            independent.append(
                {
                    "family": k,
                    "policy": policy,
                    "method": z["method"],
                    "y": z["y"],
                    "parsed": z["parsed"],
                    "original_parsed": baseline[k]["parsed"],
                }
            )
    write(out / "old-controls.csv", independent)
    print("valid", len(valid), len({z["family"] for z in valid}))


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
