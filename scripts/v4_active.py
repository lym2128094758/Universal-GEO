"""Frozen offline acquisition replay. No calls to a model service."""

import csv
import random
import sys
from collections import Counter
from dataclasses import asdict
from itertools import combinations
from pathlib import Path
from statistics import mean

from sklearn.feature_extraction.text import TfidfVectorizer

from geo.studio.v4_reward import estimate
from geo.studio.v4_sampling import LEVELS, POLICIES, Schedule, Signals, probabilities
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash, freeze
from scripts.v4_hurdle import fit_hurdle, group, split_families

SEEDS = tuple(range(41806, 41816))
BUDGET = 90
START = 30
STEP = 10


def train(selected, origin):
    rows = [r for r in selected if r["y"] is not None]
    return (
        fit_hurdle(rows + [origin[k] for k in sorted(group(rows))])
        if any(r["y"] for r in rows)
        else None
    )


def signal(row, model, rare, diverse):
    pred = (
        estimate(model, row["x"])
        if model
        else {"p_change": 0.5, "expected_gain": 0, "uncertainty": 0.5}
    )
    x = row["x"]
    cost = 1 + max(0, x[2] * (1 + x[9])) / 4
    # Concentration of visible coverage across two deterministic profiles.
    transfer = 1 - min(1, abs(x[-2] - x[-1]))
    return Signals(
        pred["p_change"],
        abs(pred["expected_gain"]),
        pred["uncertainty"],
        rare,
        diverse,
        cost,
        transfer,
    )


def evaluate(model, test):
    rows = []
    errors = []
    for r in test:
        pred = estimate(model, r["x"]) if model else {"expected_gain": 0, "rank": 0}
        if r["arm"] != "A0" and r["y"] is not None:
            errors.append(abs(pred["expected_gain"] - r["y"]))
        rows.append(r | {"rank": pred["rank"]})
    correct = []
    regret = []
    for g in group(rows).values():
        if any(r["y"] is None for r in g):
            continue
        pick = max(g, key=lambda r: (r["rank"], r["arm"] == "A0"))
        fixed = next(
            (r for r in g if r["arm"] == "A3"), next(r for r in g if r["arm"] == "A0")
        )
        regret.append(fixed["y"] - pick["y"])
        for a, b in combinations(g, 2):
            if a["y"] == b["y"]:
                continue
            product = (a["y"] - b["y"]) * (a["rank"] - b["rank"])
            correct.append(1 if product > 0 else 0.5 if product == 0 else 0)
    return {
        "test_n": len(errors),
        "mae": mean(errors),
        "pairs": len(correct),
        "accuracy": mean(correct),
        "regret": mean(regret),
    }


def replay(rows, dist, test, policy, seed):
    if any(r["split"] != "train" for r in rows) or any(
        r["split"] != "test" for r in test
    ):
        raise ValueError("split")
    origins = {r["family"]: r for r in rows if r["arm"] == "A0"}
    pool = [r for r in rows if r["arm"] != "A0"]
    visible = [{k: r[k] for k in ("family", "arm", "operation", "x")} for r in pool]
    remaining = list(range(len(pool)))
    nearest = dict.fromkeys(origins, 1.0)
    picked = []
    events = []
    rng = random.Random(seed)
    count = Counter()
    paid = {}
    model = None
    checkpoints = []
    for i in range(BUDGET):
        mode = "random" if i < START else policy
        if i % STEP == 0:
            model = train(picked, origins)
            base = {j: signal(visible[j], model, 1.0, 1.0) for j in remaining}
        signals = []
        for j in remaining:
            r = visible[j]
            s = base[j]
            signals.append(
                Signals(
                    s.nonzero,
                    s.potential,
                    s.uncertainty,
                    1 / (1 + count[r["operation"]]) ** 0.5,
                    nearest[r["family"]],
                    s.cost,
                    s.transfer,
                )
            )
        weights = probabilities(signals, mode)
        loc = rng.choices(range(len(remaining)), weights, k=1)[0]
        j = remaining.pop(loc)
        # Reveal outcomes and actual resource receipts only after choosing j.
        r = pool[j]
        k = r["family"]
        picked.append(r)
        count[r["operation"]] += 1
        for q in nearest:
            nearest[q] = min(nearest[q], dist[k][q])
        for z in [r, origins[k]]:
            if z["request"] in paid and paid[z["request"]] != (
                z["tokens"],
                z["seconds"],
            ):
                raise ValueError("receipt")
            paid[z["request"]] = (z["tokens"], z["seconds"])
        events.append(
            {
                "seed": seed,
                "policy": policy,
                "step": i + 1,
                "draw": mode,
                "pool": len(remaining) + 1,
                "family": k,
                "arm": r["arm"],
                "conditional_probability": weights[loc],
                **asdict(signals[loc]),
                "observed": int(r["y"] is not None),
                "delta": r["y"],
            }
        )
        if i + 1 in (START, BUDGET):
            valid = [z for z in picked if z["y"] is not None]
            n = len(valid)
            tokens = sum(x[0] for x in paid.values())
            seconds = sum(x[1] for x in paid.values())
            checkpoints.append(
                {
                    "seed": seed,
                    "policy": policy,
                    "budget": i + 1,
                    "valid": n,
                    "missing": i + 1 - n,
                    "nonzero": sum(z["y"] != 0 for z in valid),
                    "unique_observed_requests": len({z["request"] for z in valid}),
                    "requests": len(paid),
                    "tokens": tokens,
                    "seconds": seconds,
                    "tokens_per_valid": tokens / n,
                    "seconds_per_valid": seconds / n,
                    **evaluate(train(picked, origins), test),
                }
            )
    return {"results": checkpoints, "events": events}


def table(path):
    with path.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def fidelity(out, review):
    root = Path("research/review/engine-v3-c")
    panel = root / "panel.csv"
    answers = root / "scores.csv"
    meta = {p.name: file_hash(p) for p in [panel, answers, review]}
    scheduler = Schedule(out / "fidelity-local.json", meta, [1] * 7 + [0])
    index = {}
    for row in table(panel):
        if row["engine"] in ("GE-02", "GE-03", "GE-04"):
            index.setdefault((row["family"], row["arm"]), {})[
                int(row["engine"][-1]) - 1
            ] = int(row["hit"])
    for row in table(answers):
        k = (row["family"], row["arm"])
        if k not in index or row["role"] != "0":
            continue
        level = {"qwen25_15b": 4, "qwen3_8b": 5}[row["model"]]
        if level in index[k]:
            raise ValueError("duplicate")
        index[k][level] = (
            (int(row["correct"]) + int(row["adopted"])) / 2
            if int(row["parsed"])
            else None
        )

    def check():
        if len(index) != 60 or any(set(x) != {1, 2, 3, 4, 5} for x in index.values()):
            raise ValueError("panel")
        return len(index)

    n = scheduler.dispatch(0, "integrity", check)
    levels = []
    for l in range(8):

        def aggregate(level=l):
            observed = [v[level] for v in index.values() if v[level] is not None]
            return {"rows": len(index), "valid": len(observed), "score": mean(observed)}

        if l == 0:
            record = {"rows": n, "valid": n, "score": None}
        elif l < 6:
            record = scheduler.dispatch(l, "panel", aggregate)
        elif l == 6:

            def audit():
                z = read(review)
                return {
                    "rows": z["primary"],
                    "valid": sum(z["roles"]["E"].values()),
                    "score": None,
                    "held": z["roles"]["E"]["REVIEW_REQUIRED"],
                }

            record = scheduler.dispatch(l, "review", audit)
        else:
            record = {"rows": 0, "valid": 0, "score": None}
        levels.append(
            {
                "level": l,
                "name": LEVELS[l],
                "origin": "checked"
                if not l
                else "historical_panel"
                if l <= 5
                else "separate_blind_review"
                if l == 6
                else "disabled",
                "held": None,
                **record,
            }
        )
    write(out / "v4-levels.csv", levels)
    pairs = []
    for (k, a), v in sorted(index.items()):
        if a == "A0":
            continue
        baseline = index[k, "A0"]
        deltas = {
            f"L{i}": v[i] - baseline[i]
            if v[i] is not None and baseline[i] is not None
            else None
            for i in range(1, 6)
        }
        pairs.append({"family": k, "arm": a, **deltas})
    write(out / "v4-transfer.csv", pairs)


def run(base, fit, out, review):
    outcome = fit / "outcomes-local.json"
    design = next(base.glob("GEO-ENGINE-V2/10_*/sealed/design.json"))
    protocol = {
        "seeds": SEEDS,
        "budget": BUDGET,
        "start": START,
        "step": STEP,
        "policies": POLICIES,
        "epsilon": 0.15,
        "source": file_hash(outcome),
        "design": file_hash(design),
        "mode": "historical_replay",
        "new_generation_requests": 0,
        "prior_propensities": None,
        "script": file_hash(Path(__file__)),
        "sampler": file_hash(Path(sys.modules["geo.studio.v4_sampling"].__file__)),
    }
    freeze(out, {"protocol-local.json": protocol})
    rows = read(outcome)
    split = split_families(r["family"] for r in rows)
    if any(split[r["family"]] != r["split"] for r in rows):
        raise ValueError("leakage")
    train_rows, test = [[r for r in rows if r["split"] == s] for s in ["train", "test"]]
    docs = {r["id"]: r for r in read(design)}
    ids = sorted(group(train_rows))
    x = TfidfVectorizer(analyzer="char", ngram_range=(2, 2)).fit_transform(
        [" ".join(docs[k]["questions"][:2]) + " " + docs[k]["text"] for k in ids]
    )
    distances = (1 - (x @ x.T).toarray()).clip(0, 1)
    dist = {
        k: {q: float(distances[i, j]) if k != q else 0.0 for j, q in enumerate(ids)}
        for i, k in enumerate(ids)
    }
    decisions = []
    results = []
    from geo.studio.v4_sampling import fingerprint

    for seed in SEEDS:
        for policy in POLICIES:
            p = out / "runs" / f"{seed}-{policy}.json"
            if not p.exists():
                z = replay(train_rows, dist, test, policy, seed)
                freeze(
                    p.parent,
                    {
                        p.name: {
                            "trial": z,
                            "identity": fingerprint([protocol, seed, policy, z]),
                        }
                    },
                )
            record = read(p)
            z = record["trial"]
            if record["identity"] != fingerprint([protocol, seed, policy, z]):
                raise ValueError("unbound trial")
            decisions.extend(z["events"])
            results.extend(z["results"])
    write(out / "v4-draws.csv", decisions)
    write(out / "v4-trials.csv", results)
    summary = []
    for budget in (START, BUDGET):
        for name in POLICIES:
            g = [r for r in results if r["budget"] == budget and r["policy"] == name]
            summary.append(
                {
                    "policy": name,
                    "budget": budget,
                    "seeds": len(g),
                    **{
                        k: mean(r[k] for r in g)
                        for k in g[0]
                        if k not in {"policy", "budget", "seed"}
                    },
                }
            )
    write(out / "v4-active.csv", summary)
    fidelity(out, review)
    for r in summary[-5:]:
        print(r)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
