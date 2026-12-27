"""Family-blocked CPU training on locally generated outcome pairs only."""

import argparse
import hashlib
import json
import platform
import sqlite3
import time
import tracemalloc
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path

import numpy as np

from geo.studio.engine_shadow import FEATURES, VERSION, features, predict
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash, freeze


def key(v):
    return hashlib.sha256(
        json.dumps(v, sort_keys=True, ensure_ascii=False).encode()
    ).hexdigest()


def build(root):
    docs = read(root / "data/design.json")
    rows = []
    for j, doc in enumerate(docs):
        k = doc["id"]
        name = k + ".json"
        pool = read(root / "pool" / name)["pool"]
        logs = read(root / "trial" / name)
        obs = {
            x["arm"]: x
            for x in logs
            if x["batch"] == "primary" and x["role"] == "hidden0" and "result" in x
        }
        seen = set()
        for arm in ("A3", "A6"):
            v = pool[arm]
            if (
                not v["changed"]
                or v["safety"] != "PASS"
                or v["wp13"] != "PASS"
                or v["sha"] in seen
            ):
                continue
            seen.add(v["sha"])
            z = obs[arm]
            base = obs["A0"]
            if (
                z["sha"] != v["sha"]
                or base["sha"] != pool["A0"]["sha"]
                or z["query"] != base["query"]
            ):
                raise ValueError("detached outcome")
            if not all(
                x["engine"] == "GE-02"
                and x["budget"] == 256
                and x["chunker"] == "paragraph"
                for x in (z, base)
            ):
                raise ValueError("environment")
            if not all(x["result"]["parsed"] for x in (z, base)):
                continue
            y = (
                sum(
                    int(z["result"][metric]) - int(base["result"][metric])
                    for metric in ("correct", "adopted")
                )
                / 2
            )
            row = {
                "family": f"F{j + 1:03}",
                "arm": arm,
                "version": VERSION,
                "features": features(doc["text"], doc["questions"], v["text"], arm),
                "target": y,
                "source": base["sha"],
                "body": v["sha"],
                "reference": base["request"],
                "request": z["request"],
                "operation": v["operation"],
                "engine": "GE-02",
                "query_cluster": "hidden0",
                "gate": "PASS",
                "approved": False,
                "model": "qwen25_15b",
                "fee": 0,
                "available_ns": (root / "trial" / name).stat().st_mtime_ns,
            }
            rows.append(row)
    return rows


def dataset(path, rows, cutoff, withdraw=()):
    if type(cutoff) is not int or cutoff <= 0:
        raise ValueError("cutoff")
    with closing(sqlite3.connect(path)) as con, con:
        con.execute(
            "CREATE TABLE IF NOT EXISTS examples (id TEXT PRIMARY KEY, family TEXT, available INTEGER, body TEXT)"
        )
        con.execute("CREATE TABLE IF NOT EXISTS withdrawn (family TEXT PRIMARY KEY)")
        for v in rows:
            if (
                set(v)
                != {
                    "family",
                    "arm",
                    "version",
                    "features",
                    "target",
                    "source",
                    "body",
                    "reference",
                    "request",
                    "operation",
                    "engine",
                    "query_cluster",
                    "gate",
                    "approved",
                    "model",
                    "fee",
                    "available_ns",
                }
                or v["version"] != VERSION
                or v["arm"] not in ("A3", "A6")
                or len(v["features"]) != len(FEATURES)
                or v["gate"] != "PASS"
                or not np.isfinite(v["features"]).all()
                or v["target"] not in (-1, -0.5, 0, 0.5, 1)
            ):
                raise ValueError("feature or label breach")
            ident = key(
                [v["source"], v["body"], v["request"], v["reference"], v["version"]]
            )
            body = json.dumps(v, sort_keys=True)
            con.execute(
                "INSERT OR IGNORE INTO examples VALUES(?,?,?,?)",
                (ident, v["family"], v["available_ns"], body),
            )
            if (
                con.execute(
                    "SELECT body FROM examples WHERE id=?", (ident,)
                ).fetchone()[0]
                != body
            ):
                raise ValueError("conflicting duplicate")
        con.executemany(
            "INSERT OR IGNORE INTO withdrawn VALUES(?)", [(f,) for f in withdraw]
        )
        result = [
            json.loads(x[0])
            for x in con.execute(
                "SELECT body FROM examples WHERE available<=? AND family NOT IN (SELECT family FROM withdrawn) ORDER BY id",
                (cutoff,),
            )
        ]
        denied = con.execute("SELECT count(*) FROM withdrawn").fetchone()[0]
    if denied:
        (path.parent / "REVOKED").write_text(
            "Retraining and review required", encoding="utf8"
        )
    if len({(x["family"], x["body"]) for x in result}) != len(result):
        raise ValueError("duplicate candidate")
    return result


def grouped(data):
    by = defaultdict(list)
    for x in data:
        by[x["family"]].append(x)
    if len({x["source"] for x in data}) != len(by) or any(
        len({x["source"] for x in a}) != 1 for a in by.values()
    ):
        raise ValueError("family leakage")
    return by


def fit(data):
    groups = grouped(data)
    arr = np.array([x["features"] for x in data], dtype=float)
    y = np.array([x["target"] for x in data])
    center = arr.mean(0)
    sd = np.maximum(arr.std(0), 1e-6)
    sd[sd < 1e-5] = 1
    z = (arr - center) / sd
    beta = np.linalg.solve(z.T @ z + 12 * np.eye(z.shape[1]), z.T @ (y - y.mean()))
    pairs = []
    for options in groups.values():
        opts = [(0, np.zeros(len(FEATURES)))] + [
            (x["target"], np.array(x["features"]) / sd) for x in options
        ]
        pairs.extend(
            (x1 - x2) * np.sign(a - b)
            for j, (a, x1) in enumerate(opts)
            for b, x2 in opts[:j]
            if a != b
        )
    if not pairs:
        raise ValueError("no preferences")
    arrpairs = np.array(pairs)
    w = np.zeros(len(FEATURES))
    for _ in range(350):
        grad = (
            arrpairs.T @ (1 / (1 + np.exp(np.clip(arrpairs @ w, -40, 40)))) / len(pairs)
            - 0.15 * w
        )
        w += 0.025 * grad
    return {
        "version": VERSION,
        "state": "SHADOW",
        "features": list(FEATURES),
        "mean": center.tolist(),
        "scale": sd.tolist(),
        "lower": arr.min(0).tolist(),
        "upper": arr.max(0).tolist(),
        "ridge": beta.tolist(),
        "bias": float(y.mean()),
        "rank": w.tolist(),
        "preferences": len(pairs),
        "snapshot": key(data),
    }


def train(data):
    groups = grouped(data)
    folds = {g: int(key([3102, g])[:8], 16) % 5 for g in groups}
    results = []
    policies = []
    curve = []
    for i in range(5):
        a = [x for x in data if folds[x["family"]] != i]
        b = [x for x in data if folds[x["family"]] == i]
        if {x["source"] for x in a} & {x["source"] for x in b} or not b:
            raise ValueError("split")
        model = fit(a)
        for frac in (0.5, 1.0):
            ids = sorted({x["family"] for x in a}, key=lambda x: key([3102, x]))
            trainpart = [x for x in a if x["family"] in ids[: round(len(ids) * frac)]]
            fitted = fit(trainpart)
            curve.append(
                {
                    "fold": i,
                    "frac": frac,
                    "n": len(trainpart),
                    "mae": float(
                        np.mean(
                            [
                                abs(
                                    predict(fitted, x["features"], False)[0]
                                    - x["target"]
                                )
                                for x in b
                            ]
                        )
                    ),
                }
            )
        for g, opts in grouped(b).items():
            pred = {"A0": (0, 0, 0)}
            for v in opts:
                arm = v["arm"]
                y = v["target"]
                peers = [x["target"] for x in a if x["arm"] == arm]
                ridge, rank = predict(model, v["features"], False)
                results.append(
                    {
                        "family": g,
                        "arm": arm,
                        "fold": i,
                        "y": y,
                        "zero": 0,
                        "prior": sum(peers) / (10 + len(peers)),
                        "ridge": ridge,
                        "rank": rank,
                    }
                )
                pred[arm] = (y, ridge, rank)
            fixed = "A3" if "A3" in pred else "A0"
            rule = (
                fixed if fixed != "A0" else next(iter(sorted(set(pred) - {"A0"})), "A0")
            )
            names = sorted(pred)
            for policy, choice in {
                "no_op": "A0",
                "old_same_gate": "A0",
                "fixed": fixed,
                "rule": rule,
                "random": names[int(key([g, 3102])[:8], 16) % len(names)],
                "ridge": max(names, key=lambda k: pred[k][1]),
                "rank": max(names, key=lambda k: pred[k][2]),
                "oracle": max(names, key=lambda k: pred[k][0]),
            }.items():
                policies.append(
                    {
                        "family": g,
                        "policy": policy,
                        "choice": choice,
                        "delta": pred[choice][0],
                    }
                )
    obj = fit(data)
    report = {}
    for k in ("zero", "prior", "ridge"):
        err = np.array([r[k] - r["y"] for r in results])
        residual = defaultdict(list)
        for r in results:
            residual[r["family"]].append(abs(r[k] - r["y"]))
        ae = np.array([np.mean(v) for v in residual.values()])
        boot = np.random.default_rng(3102).choice(ae, (2000, len(ae))).mean(axis=1)
        report[k] = {
            "mae": float(np.abs(err).mean()),
            "bias": float(err.mean()),
            "direction": float(
                np.mean([np.sign(r[k]) == np.sign(r["y"]) for r in results])
            ),
            "family_mae": float(ae.mean()),
            "ci": np.quantile(boot, [0.025, 0.975]).tolist(),
        }
    obj["mae"] = report["ridge"]["mae"]
    report["policies"] = {
        k: float(np.mean([z["delta"] for z in policies if z["policy"] == k]))
        for k in sorted({x["policy"] for x in policies})
    }
    return obj, {
        "n": len(data),
        "families": len(groups),
        "folds": folds,
        "results": results,
        "policies": policies,
        "curve": curve,
        "metrics": report,
        "labels": dict(Counter(str(x["target"]) for x in data)),
    }


def run(root, out):
    out.mkdir(exist_ok=True, parents=True)
    rows = build(root)
    path = out / "warehouse.sqlite"
    cutoff = max(z["available_ns"] for z in rows)
    examples = dataset(path, rows, cutoff)
    if examples != dataset(path, rows, cutoff):
        raise ValueError("non-idempotent import")
    tracemalloc.start()
    t = time.monotonic()
    obj, report = train(examples)
    elapsed = time.monotonic() - t
    peak = tracemalloc.get_traced_memory()[1]
    tracemalloc.stop()
    freeze(out, {"snapshot.json": examples, "model.json": obj, "oof.json": report})
    info = {
        "seconds": elapsed,
        "python_peak_bytes": peak,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "snapshot": obj["snapshot"],
        "model": file_hash(out / "model.json"),
        "seed": 3102,
        "cutoff_ns": cutoff,
        "code": file_hash(Path(__file__)),
        "trained": ["M04 ridge", "M05 pairwise logistic"],
    }
    if not (out / "training.json").exists():
        freeze(out, {"training.json": info})
    print(report["n"], report["families"], obj["preferences"], report["metrics"])


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    for name in ("root", "out"):
        p.add_argument(name, type=Path)
    a = p.parse_args()
    run(a.root, a.out)
