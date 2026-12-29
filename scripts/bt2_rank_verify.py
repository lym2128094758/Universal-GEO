"""Check the public paired ledger or reconstruct the frozen local fit."""

import csv
import json
import sys
from collections import Counter
from pathlib import Path

from scipy.stats import binomtest

from geo.studio.v4_reward import read_model
from scripts.bt2_rank_audit import HIST_DIGEST, read, save


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def verify(public):
    scores = table(public / "bt02-outcomes.csv")
    perf = table(public / "bt02-performance.csv")
    support = table(public / "bt02-support.csv")
    by = {}
    for row in scores:
        nr = row["cohort"], row["role"], row["method"], row["seed"]
        arm = by.setdefault(nr, {})
        assert row["family"] not in arm
        arm[row["family"]] = row
    for r in perf:
        proposed = by[r["cohort"], r["role"], r["method"], r["seed"]]
        baseline = by[r["cohort"], r["role"], r["comparison"], "74021"]
        assert proposed.keys() == baseline.keys()
        ds = Counter(
            int(a["adopted"]) - int(baseline[k]["adopted"]) for k, a in proposed.items()
        )
        assert [len(proposed), ds[1], ds[-1], ds[0]] == [
            int(r[c]) for c in ("n", "win", "loss", "tie")
        ]
        if r["method"] != "ORACLE":
            p = binomtest(ds[1], ds[1] + ds[-1], 0.5).pvalue if ds[1] + ds[-1] else 1
            assert abs(p - float(r["p_exact"])) < 1e-12
        assert sum(int(x["adopted"]) for x in proposed.values()) == int(r["strict"])
        both = [
            k for k in proposed if proposed[k]["parsed"] == baseline[k]["parsed"] == "1"
        ]
        assert len(both) == int(r["both_parsed"])
        assert sum(int(proposed[k]["adopted"]) for k in both) == int(r["strict_parsed"])
        assert sum(int(baseline[k]["adopted"]) for k in both) == int(
            r["reference_strict_parsed"]
        )
    positions = {(s["cohort"], s["family"], s["candidate_id"]): s for s in support}
    assert len(positions) == len(support)
    for r in scores:
        if r["method"] == "ORACLE":
            assert not r["candidate_id"] and not r["operation"]
            continue
        s = positions[r["cohort"], r["family"], r["candidate_id"]]
        assert r["operation"] == s["operation"] and r["changed"] == s["changed"]
    counts = read(public / "bt02-audit.json")
    for d in counts["domains"]:
        sub = [x for x in support if x["cohort"] == d["cohort"]]
        assert d["eligible_rows"] == len(sub)
        assert d["supported_edits"] == sum(
            x["state"] == "SHADOW" and x["changed"] == "1" for x in sub
        )
        assert d["e06_edits"] == sum(x["operation"] == "E06" for x in sub)
    return {
        "score_positions": len(scores),
        "comparisons": len(perf),
        "eligible_positions": len(support),
    }


def reconstruct(base, fit, out):
    """Re-fit existing numeric artifact on the same historical rows only."""
    import numpy as np

    from scripts.v4_hurdle import fit_hurdle, observations

    rows = observations(base)
    prior = read(fit / "outcomes-local.json")
    assert rows == prior
    training = [r for r in rows if r["split"] == "train" and r["y"] is not None]
    calibration = [r for r in rows if r["split"] == "calibrate" and r["y"] is not None]
    regenerated = fit_hurdle(training, calibration)
    model = read_model(fit / "reward-model.json", HIST_DIGEST)
    assert regenerated.keys() == model.keys()
    delta = {}
    for k in model:
        if k in ("state", "version", "features"):
            assert regenerated[k] == model[k]
        else:
            delta[k] = float(np.max(np.abs(np.array(regenerated[k]) - model[k])))
            assert delta[k] < 1e-12
    receipt = {
        "rows": len(rows),
        "fit_rows": len(training),
        "calibration_rows": len(calibration),
        "max_abs_difference": max(delta.values()),
        "new_labels": 0,
        "versions_changed": 0,
        "production_weights": 0,
    }
    save(out / "bt02-fit-replay.json", receipt)
    return receipt


if __name__ == "__main__":
    if sys.argv[1] == "public":
        value = verify(Path(sys.argv[2]))
    elif sys.argv[1] == "fit":
        value = reconstruct(*(Path(x) for x in sys.argv[2:]))
    else:
        raise ValueError("expected public or fit")
    print(json.dumps(value, ensure_ascii=False), flush=True)
