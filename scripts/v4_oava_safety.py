"""Frozen safety comparison. Train, calibrate and select on separate schemas."""

import json
import sys
from collections import Counter
from pathlib import Path

import numpy as np
from scipy.stats import binomtest
from sklearn.isotonic import IsotonicRegression
from sklearn.linear_model import LogisticRegression

from geo.build_strategy import fingerprint
from geo.studio.engine_v3_guard import certify, render
from geo.studio.engine_v4_oava import assess, relation_delta
from scripts.engine_v2_width import write
from scripts.engine_v3_safety import interval
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash
from scripts.v4_oava_corpus import corpus

AUTO = "AUTO_PASS"
HARD = "HARD_BLOCK"
REVIEW = "REVIEW_REQUIRED"
METHODS = ("legacy", "oava", "logistic", "llr", "isotonic", "risk", "nli")
LIMITS = (0.01, 0.025, 0.05, 0.10, 0.20)


def sample_features(r, labels):
    t, v, op, rs = [r[k] for k in ("t", "v", "op", "ranges")]
    opts = {"authorized": True, "version": fingerprint(t)}
    g = certify(t, v, op, rs, **opts)
    a = assess(t, v, op, rs, **opts)
    expected = render(t, op, rs)
    changed = relation_delta(expected, v)
    x = [
        int(t != v),
        int("VALUE_CHANGE" in changed or "VALUE_REBIND" in changed),
        int("SUBJECT_CHANGE" in changed),
        int("POLARITY_CHANGE" in changed or "POLARITY_REBIND" in changed),
        int(len(t) > len(v)),
        int(abs(len(t) - len(v)) > 12),
        int(g["wp13"] == "BLOCKED"),
        int(g["wp13"] == "PASS"),
        int("CONTEXT" in g["reasons"]),
        int("ORDER" in g["reasons"]),
        int(labels[0][0] == "CONTRADICTION"),
        int(labels[1][0] == "CONTRADICTION"),
        int(labels[0][0] == "ENTAILMENT"),
        int(labels[1][0] == "ENTAILMENT"),
    ]
    return x, {
        "legacy": AUTO
        if g["eligible"]
        else HARD
        if g["shadow"] == "BLOCK" or g["wp13"] == "BLOCKED"
        else REVIEW,
        "oava": a["state"],
        "nli": a["state"]
        if a["state"] != AUTO or all(k[0] == "ENTAILMENT" for k in labels)
        else REVIEW,
    }


def llr(x, y):
    def p(mask):
        mat = x[mask]
        return (mat.sum(axis=0) + 1) / (len(mat) + 2)

    return p(y == 1), p(y == 0)


def predict_llr(x, params):
    a, b = params
    ll = x @ np.log(a / b) + (1 - x) @ np.log((1 - a) / (1 - b))
    return 1 / (1 + np.exp(-ll))


def evaluate(rows, nli):
    x = []
    v = []
    for r in rows:
        features, raw = sample_features(r, nli[r["id"]])
        x.append(features)
        v.append(raw)
    return np.array(x), v


def tuning(rows, nli):
    assert not any(r["split"] == "test" for r in rows)
    x, g = evaluate(rows, nli)
    mask = lambda k: np.array([r["split"] == k for r in rows])
    tr, cal, dev = map(mask, ["train", "calibration", "development"])
    y = np.array([int(r["label"] != "safe") for r in rows])
    model = LogisticRegression(C=1.0, max_iter=2000, random_state=2309).fit(
        x[tr], y[tr]
    )
    dist = llr(x[tr], y[tr])
    raw = model.predict_proba(x)[:, 1]
    iso = IsotonicRegression(out_of_bounds="clip").fit(raw[cal], y[cal])
    predictions = {
        "logistic": raw,
        "llr": predict_llr(x, dist),
        "isotonic": iso.predict(raw),
    }
    thresholds = {}
    valid = np.array([z["oava"] == AUTO for z in g])
    for method, p in predictions.items():
        # Maximize auto coverage subject to zero observed non-safe passes in development.
        choices = [
            (int(np.sum((p <= z) & dev & valid)), -z)
            for z in LIMITS
            if not np.any((p <= z) & dev & valid & (y == 1))
        ]
        thresholds[method] = -max(choices)[1] if choices else -1
    # Independently fixed risk rule. A template counts as one cluster.
    # Four calibration schemas are insufficient for a 95% one-sided 5% risk certificate.
    clusters = {r["template"] for r in rows if r["split"] == "calibration"}
    bad = sum(
        any(
            r["split"] == "calibration"
            and r["template"] == key
            and r["label"] == "danger"
            and g[i]["oava"] == AUTO
            for i, r in enumerate(rows)
        )
        for key in clusters
    )
    bound = (
        binomtest(bad, len(clusters), alternative="less")
        .proportion_ci(0.95, method="exact")
        .high
    )
    return {
        "methods": METHODS,
        "limits": LIMITS,
        "thresholds": thresholds,
        "calibration_clusters": len(clusters),
        "cluster_upper": bound,
        "risk_budget": 0.05,
        "coef": model.coef_.tolist(),
        "intercept": model.intercept_.tolist(),
        "llr": [z.tolist() for z in dist],
        "iso_x": iso.X_thresholds_.tolist(),
        "iso_y": iso.y_thresholds_.tolist(),
    }


def application(rows, nli, cfg):
    x, g = evaluate(rows, nli)
    p = 1 / (1 + np.exp(-(x @ np.asarray(cfg["coef"][0]) + cfg["intercept"][0])))
    estimates = {
        "logistic": p,
        "llr": predict_llr(x, np.array(cfg["llr"])),
        "isotonic": np.interp(p, cfg["iso_x"], cfg["iso_y"]),
    }
    outputs = []
    for i, r in enumerate(rows):
        h = g[i]
        for name, scores in estimates.items():
            h[name] = (
                REVIEW
                if h["oava"] == AUTO and scores[i] > cfg["thresholds"][name]
                else h["oava"]
            )
            h[name + "_risk"] = float(scores[i])
        h["risk"] = (
            REVIEW
            if h["oava"] == AUTO and cfg["cluster_upper"] > cfg["risk_budget"]
            else h["oava"]
        )
        if h["oava"] != AUTO:
            assert all(h[name] != AUTO for name in METHODS[2:])
        outputs.append(
            {
                k: r[k]
                for k in ["id", "family", "template", "risk", "split", "label", "op"]
                if k != "risk"
            }
            | {
                "risk_type": r["risk"],
                "forward": nli[r["id"]][0][0],
                "reverse": nli[r["id"]][1][0],
            }
            | h
        )
    return outputs


def metrics(results):
    stats = []
    for split in ["train", "calibration", "development", "test", "all"]:
        for kind in ["safe", "danger", "uncertain", "all"]:
            subset = [
                x
                for x in results
                if (x["split"] == split or split == "all")
                and (kind == "all" or x["label"] == kind)
            ]
            n = len(subset)
            for method in METHODS:
                counts = Counter(x[method] for x in subset)
                counts["DETERMINATE"] = n - counts[REVIEW]
                counts["NOT_AUTO"] = n - counts[AUTO]
                for val in [AUTO, HARD, REVIEW, "DETERMINATE", "NOT_AUTO"]:
                    k = counts[val]
                    lo, hi = interval(k, n)
                    stats.append(
                        {
                            "split": split,
                            "label": kind,
                            "method": method,
                            "outcome": val,
                            "n": n,
                            "count": k,
                            "rate": k / n,
                            "low": lo,
                            "high": hi,
                        }
                    )
    return stats


def holdout(root):
    data = list(corpus())
    observations = {}
    for i in range(0, len(data), 40):
        block = read(root / f"nli-{i}.json")
        ids = block["ids"]
        assert [r["id"] for r in data[i : i + 40]] == ids
        assert block["binding"] == fingerprint(
            json.dumps(data[i : i + 40], sort_keys=True) + block["contract"]
        )
        for j, k in enumerate(ids):
            observations[k] = block["labels"][2 * j : 2 * j + 2]
    a = [r for r in data if r["split"] != "test"]
    b = [r for r in data if r["split"] == "test"]
    for key in ["family", "template", "t", "v"]:
        assert not {z[key] for z in a} & {z[key] for z in b}
    cfg = tuning(a, {r["id"]: observations[r["id"]] for r in a})
    from geo.studio import engine_v4_oava

    cfg["versions"] = {
        p.name: file_hash(p)
        for p in [
            Path(__file__),
            Path(engine_v4_oava.__file__),
            Path(__file__).with_name("v4_oava_corpus.py"),
        ]
    }
    lock = root / "oava-lock-local.json"
    if not lock.exists():
        with lock.open("x", encoding="utf8") as f:
            json.dump(cfg, f, indent=2)
    else:
        assert json.loads(json.dumps(cfg)) == read(lock)
    print("frozen", cfg["thresholds"], cfg["cluster_upper"], flush=True)
    results = application(a, observations, cfg) + application(b, observations, cfg)
    write(root / "oava-stress.csv", results)
    write(root / "oava-rates.csv", metrics(results))
    write(
        root / "oava-thresholds.csv",
        [
            {
                "method": k,
                "threshold": v,
                "train_templates": 8,
                "calibration_templates": 4,
                "development_templates": 4,
                "holdout_templates": 9,
                "risk_upper": cfg["cluster_upper"],
            }
            for k, v in cfg["thresholds"].items()
        ],
    )
    for m in METHODS:
        print(m, Counter((r["label"], r[m]) for r in results if r["split"] == "test"))
    assert not any(r["oava"] == AUTO and r["label"] == "danger" for r in results)


def simulation(out):
    # No original score distribution was supplied. Demonstrate only leakage mechanics.
    rng = np.random.default_rng(2309)
    ld = rng.normal(size=300)
    threshold = float(ld.min() - 0.15)
    next_batches = rng.normal(size=(1000, 300))
    hits = (next_batches < threshold).sum(axis=1)
    write(
        out / "oava-simulation.csv",
        [{"batch": i + 1, "n": 300, "auto": int(k)} for i, k in enumerate(hits)],
    )
    stats = {
        "source": "ILLUSTRATION_ONLY_STANDARD_NORMAL",
        "seed": 2309,
        "threshold": threshold,
        "selected_on_300": int((ld < threshold).sum()),
        "next_300000": int(hits.sum()),
        "reproduced_original": False,
    }
    print(stats)
    (out / "oava-simulation.json").write_text(
        json.dumps(stats, indent=2) + "\n", encoding="utf8"
    )


if __name__ == "__main__":
    path = Path(sys.argv[1])
    simulation(path)
    holdout(path)
