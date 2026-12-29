"""BT003-09. Public paired analysis of historical observations."""

import argparse
import csv
import json
from collections import Counter, defaultdict
from pathlib import Path
from statistics import mean

import numpy as np
from scipy.stats import kendalltau, spearmanr
from sklearn.metrics import average_precision_score, roc_auc_score

from scripts.bt2_rank_audit import write

SIGNALS = (
    "visible_mean",
    "visible_min",
    "fixed",
    "sparse",
    "coverage",
    "bm25",
    "evidence_bm25",
    "evidence_rr",
    "top_target",
    "packed_target",
    "hit",
    "unique_recall",
    "joint",
    "condition",
    "context",
    "source_offset",
    "evidence_slot",
    "slot_offset",
    "literal_distance",
    "subject_distance",
    "untruncated",
    "fact_density",
    "answer_present",
    "budget_used",
    "competitors",
    "repeat",
)
LABELS = ("joint", "correct", "adopted")
SEED = 93017
EPS = 1e-9


def table(p):
    with p.open(encoding="utf-8-sig", newline="") as stream:
        return list(csv.DictReader(stream))


def numeric(v):
    if not v:
        return None
    return float(v) if "." in v or "e" in v.lower() else int(v)


def observations(public):
    history = public.parent / "core-breakthrough002"
    layout = {
        (r["family"], r["arm"], r["role"]): numeric(r["subject_fact_chars"])
        for r in table(history / "bt11-layout.csv")
    }
    records = []
    seen = set()
    owners = {}
    for data in table(public / "gain-observations.csv"):
        r = {
            k: (v if k in {"family", "id", "operation"} else numeric(v))
            for k, v in data.items()
        }
        key = (r["family"], r["role"], r["id"])
        if key in seen or owners.setdefault(r["request"], r["family"]) != r["family"]:
            raise ValueError("duplicate row or shared cross-family prompt")
        seen.add(key)
        tag = {"noop": "B0", "E06": "SAFE_E06"}.get(r["operation"])
        r["subject_distance"] = layout.get(
            (r["family"], tag, "hidden" + str(r["role"]))
        )
        records.append(r)
    if (
        len({r["family"] for r in records}) != 300
        or len(seen) != 2549
        or len(owners) != 1787
        or sum(r["aliases"] for r in records) != 11063
    ):
        raise ValueError("incomplete FIX-001 pair ledger")
    return records


def sign(v):
    return int(v > EPS) - int(v < -EPS)


def grouped(rows, keys):
    out = defaultdict(list)
    for r in rows:
        out[tuple(r[k] for k in keys)].append(r)
    return out


def pairs(rows):
    for group in grouped(rows, ("family", "role")).values():
        (base,) = [x for x in group if not x["edit"]]
        for r in group:
            if r["edit"]:
                yield base, r


def delta(a, b, k):
    if a[k] is None or b[k] is None:
        return None
    return b[k] - a[k]


def ratio(a, b):
    return float(a / b) if b else None


def classify(x, y):
    if not len(x):
        return {
            "spearman": None,
            "kendall": None,
            "direction": None,
            "positive_recall": None,
            "negative_recall": None,
            "auroc": None,
            "auprc": None,
        }
    x = np.asarray(x, dtype=float)
    y = np.asarray(y, dtype=float)
    sx = np.where(np.abs(x) <= EPS, 0, np.sign(x))
    valid = len(set(x)) > 1 and len(set(y)) > 1
    positive = y > 0
    negative = y < 0
    binary = positive.any() and not positive.all()
    return {
        "spearman": float(spearmanr(x, y).statistic) if valid else None,
        "kendall": float(kendalltau(x, y).statistic) if valid else None,
        "direction": ratio(((sx == y) & (y != 0)).sum(), (y != 0).sum()),
        "positive_recall": ratio(((sx > 0) & positive).sum(), positive.sum()),
        "negative_recall": ratio(((sx < 0) & negative).sum(), negative.sum()),
        "auroc": float(roc_auc_score(positive, x)) if binary else None,
        "auprc": float(average_precision_score(positive, x)) if binary else None,
    }


def interval(values):
    """Bootstrap whole families, not individual answers, aliases or candidates."""
    if not values:
        return (None, None, None)
    f = np.asarray([mean(v) for v in values.values()])
    rng = np.random.default_rng(SEED)
    sample = rng.choice(f, (4000, len(f)), replace=True).mean(axis=1)
    lo, hi = np.quantile(sample, [0.025, 0.975])
    return float(f.mean()), float(lo), float(hi)


def diagnostic(rows):
    quadrants = []
    matrix = []
    for cohort in ("ALL", "F", "G"):
        for scope in ("observed", "eligible"):
            group = [
                r
                for r in rows
                if (r["family"].startswith(cohort) or cohort == "ALL")
                and (r["eligible"] or scope == "observed")
            ]
            pp = list(pairs(group))
            for role in (0, 1):
                counts = Counter(
                    (sign(delta(a, b, "visible_mean")), delta(a, b, "adopted"))
                    for a, b in pp
                    if a["role"] == role
                )
                for x in (-1, 0, 1):
                    for y in (-1, 0, 1):
                        quadrants.append(
                            {
                                "cohort": cohort,
                                "scope": scope,
                                "role": role,
                                "proxy": x,
                                "strict": y,
                                "n": counts[x, y],
                            }
                        )
            for outcome in LABELS:
                for metric in SIGNALS:
                    values = []
                    covered = defaultdict(list)
                    for a, b in pp:
                        x = delta(a, b, metric)
                        if x is None:
                            continue
                        if metric in {
                            "source_offset",
                            "evidence_slot",
                            "slot_offset",
                            "literal_distance",
                            "subject_distance",
                            "repeat",
                            "competitors",
                        }:
                            x = -x
                        y = delta(a, b, outcome)
                        values.append((x, y))
                        if y:
                            covered[a["family"]].append(int(sign(x) == y))
                    x, y = zip(*values, strict=True) if values else ([], [])
                    mid, lo, hi = interval(covered)
                    matrix.append(
                        dict(
                            cohort=cohort,
                            scope=scope,
                            outcome=outcome,
                            signal=metric,
                            n=len(x),
                            up=y.count(1),
                            down=y.count(-1),
                            ties=y.count(0),
                            families_changed=len(covered),
                            family_direction=mid,
                            lo=lo,
                            hi=hi,
                            **classify(x, y),
                        )
                    )
    return quadrants, matrix


def cases(public, rows):
    old = table(public.parent / "core-breakthrough002" / "bt10-pairs.csv")
    policies = {(r["family"], r["arm"]): r for r in old}
    result = []
    for a, b in pairs(rows):
        k = a["family"]
        if k not in {"F018", "F043", "F046"} or b["operation"] != "E06" or a["role"]:
            continue
        short = policies[k, "E06_FIRST"]
        if (
            b["id"] != short["id"]
            or abs(delta(a, b, "visible_mean") - float(short["mean"])) > EPS
            or b["adopted"] != int(short["adopted"])
            or a["adopted"] != int(policies[k, "NO_OP"]["adopted"])
        ):
            raise ValueError("short-answer replay differs from BT-10")
        r = {
            "family": k,
            "proxy": delta(a, b, "visible_mean"),
            "new": policies[k, "NEW"]["id"],
            "b9": policies[k, "B9_ORIGINAL"]["id"],
            "same_prompt": int(a["request"] == b["request"]),
        }
        for fld in (
            "fixed",
            "sparse",
            "coverage",
            "evidence_slot",
            "slot_offset",
            "hit",
            "parsed",
            "correct",
            "exact",
            "target",
            "fact",
            "adopted",
        ):
            r[fld + "_original"] = a[fld]
            r[fld + "_short"] = b[fld]
        result.append(r)
    if len(result) != 3:
        raise ValueError("missing a named discrepancy")
    return result


def engine_checks(public):
    rows = table(public / "gain-engines.csv")
    seen = {}
    for (family, role, engine, budget), group in grouped(
        rows, ("family", "role", "engine", "budget")
    ).items():
        arms = {r["arm"]: r for r in group}
        if len(arms) != len(group) or "B0" not in arms:
            raise ValueError("ambiguous engine comparison")
        if "SAFE_E06" in arms:
            seen[family, role, engine, budget] = int(
                arms["SAFE_E06"]["required_facts"]
            ) - int(arms["B0"]["required_facts"])
    data = []
    for engine, budget in sorted({(k[2], k[3]) for k in seen}):
        ds = [
            (d, seen[f, j, "GE-02", b])
            for (f, j, e, b), d in seen.items()
            if (e, b) == (engine, budget)
        ]
        data.append(
            {
                "engine": engine,
                "budget": int(budget),
                "pairs": len(ds),
                "win": sum(d > 0 for d, _ in ds),
                "loss": sum(d < 0 for d, _ in ds),
                "ties": sum(d == 0 for d, _ in ds),
                "vs_bm25_opposite": sum(d * r < 0 for d, r in ds),
                "vs_bm25_different": sum(d != r for d, r in ds),
            }
        )
    return data


def exposure_checks(public):
    """Pair fixed-budget rank and proxy deltas with evidence recall, never impute model outcomes."""
    data = table(public / "gain-engines.csv")
    ledger = []
    for (family, role, engine, budget), group in grouped(
        data, ("family", "role", "engine", "budget")
    ).items():
        arms = {r["arm"]: r for r in group}
        if "SAFE_E06" not in arms:
            continue
        a, b = arms["B0"], arms["SAFE_E06"]

        def reciprocal(r):
            return 1 / int(r["evidence_rank"]) if r["evidence_rank"] else 0.0

        ledger.append(
            {
                "family": family,
                "role": role,
                "engine": engine,
                "budget": budget,
                "proxy_delta": float(b["lexical_proxy"]) - float(a["lexical_proxy"]),
                "rank_delta": reciprocal(b) - reciprocal(a),
                "evidence_delta": int(b["required_facts"]) - int(a["required_facts"]),
            }
        )
    by_key = {(r["family"], r["role"], r["engine"], r["budget"]): r for r in ledger}
    for r in ledger:
        ref = by_key[r["family"], r["role"], "GE-02", r["budget"]]
        r["reversal"] = int(r["evidence_delta"] * ref["evidence_delta"] < 0)
        r["proxy_reversal"] = int(sign(r["proxy_delta"]) * sign(ref["proxy_delta"]) < 0)
    return ledger


def compute(public):
    rows = observations(public)
    quad, diagnostics = diagnostic(rows)
    return {
        "cases": cases(public, rows),
        "quadrants": quad,
        "metrics": diagnostics,
        "engine-sensitivity": engine_checks(public),
        "engine-exposure": exposure_checks(public),
    }


def verify(public, compute_tables=compute):
    expected = compute_tables(public)
    for name, rows in expected.items():
        saved = table(public / ("gain-" + name + ".csv"))
        for r, t in zip(rows, saved, strict=True):
            if r.keys() != t.keys():
                raise ValueError(name + " schema drift")
            for k, v in r.items():
                if isinstance(v, float):
                    if not np.isclose(v, float(t[k]), rtol=0, atol=1e-8):
                        raise ValueError(name + " numeric drift " + k)
                elif t[k] != ("" if v is None else str(v)):
                    raise ValueError(name + " value drift " + k)
    return {name: len(rows) for name, rows in expected.items()}


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("build", "verify"))
    parser.add_argument("public", type=Path)
    args = parser.parse_args()
    if args.action == "build":
        for name, records in compute(args.public).items():
            write(args.public / ("gain-" + name + ".csv"), records)
    print(json.dumps(verify(args.public)))
