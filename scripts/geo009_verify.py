"""Independent stdlib recalculation from de-identified records. No project imports."""

import csv
import json
from collections import Counter
from pathlib import Path
from statistics import mean

ROOT = Path(__file__).resolve().parents[1] / "research/results/core-research009"


def check(ok):
    if not ok:
        raise ValueError("R1 evidence mismatch")


def table(root, name, keys):
    with (root / (name + ".csv")).open(encoding="utf8", newline="") as f:
        rows = list(csv.DictReader(f, strict=True))
    result = {tuple(r[k] for k in keys.split()): r for r in rows}
    check(len(result) == len(rows))
    return result


def verify(root=ROOT):
    offers = table(root, "offers", "family op")
    ledger = table(root, "ledger", "arm op family q")
    aux = table(root, "marker_audit", "arm op family q")
    pairs = table(root, "pairs", "arm op family q")
    predictions = table(root, "oof", "arm label family q")
    report = json.loads((root / "effects.json").read_text(encoding="utf8"))
    stats = json.loads((root / "training.json").read_text(encoding="utf8"))
    check(len(offers) == 480 and len(ledger) == 20 and ledger.keys() == aux.keys())
    check(len(pairs) == 12 and len(predictions) == 16)
    check(len({r["request"] for r in ledger.values()}) == report["attempts"] == 20)
    check(Counter(r["format"] for r in aux.values()) == report["formats"])
    check(sum(int(r["tokens"]) for r in ledger.values()) == report["tokens"])
    eligible = {(k, o) for (k, o), r in offers.items() if r["all"] == "PASS"}
    check(eligible == {("R090", "H"), ("R090", "E"), ("R035", "E")})
    for key, r in ledger.items():
        a, o, k, q = key
        m = aux[key]
        check(
            r["status"] == "complete"
            and r["request"] == m["request"]
            and r["reference_bound"] == "1"
        )
        check(
            all(
                r[f] == "UNKNOWN"
                for f in ("correct", "complete", "semantic_support", "causal")
            )
        )
        check(r["target_in"] == r["anchor"] == "1" and r["split"] == "0")
        check(
            r["citations"] == r["strict"] == r["target_cited"] == "0"
            and float(r["share"]) == float(r["chars"]) == 0
        )
        target = m["explicit_id"] in r["target"].split("|")
        check(int(m["id_target"]) == target)
        check(
            int(m["id_strict"])
            == (
                target
                and r["match"]
                == m["ref_link"]
                == m["id_located"]
                == m["quote_target"]
                == "1"
            )
        )
        r.update(m)
    for a in "AB":
        for o in "HE":
            keys = sorted(k for k, t in eligible if t == o)
            group = report["by_arm"][a + "_" + o]
            check(sorted(group["families"]) == keys)
            for label in ("strict", "id_strict"):
                cells = Counter()
                ds = []
                for k in keys:
                    changes = []
                    for q in "12":
                        key = (a, o, k, q)
                        b = ledger[a, "O", k, q]
                        t = ledger[key]
                        p = pairs[key]
                        check(
                            p["base"] == b["request"]
                            and p["edit"] == t["request"] != p["base"]
                        )
                        check(
                            t["edit_seen"] == p["visible"] == "1"
                            and int(p["different_answer"])
                            == (b["answer"] != t["answer"])
                        )
                        d = int(t[label]) - int(b[label])
                        check(d == float(p[label]))
                        changes.append(d)
                    cells["".join("=+-"[v] for v in changes)] += 1
                    ds.append(mean(changes))
                    check(group[label]["minimum"][k] == min(changes))
                z = group[label]
                check(
                    Counter(z["grid"]) == cells and z["edited"]["pp"] == 100 * mean(ds)
                )
                check(
                    z["edited"]["n"] == len(keys) and z["identities"] == 120 - len(keys)
                )
                check(abs(z["fallback_120"]["pp"] - 100 * sum(ds) / 120) < 1e-10)
                if o == "E":
                    validate_folds(
                        predictions, ledger, keys, a, label, stats[a + "_" + label]
                    )
    print("R1 independent check OK")


def validate_folds(predictions, ledger, keys, a, label, stats):
    errors = {"model": [], "zero": []}
    outcomes = {name: [] for name in stats["policies"]}
    for k in keys:
        (train,) = [t for t in keys if t != k]
        rows = [predictions[a, label, k, q] for q in "12"]
        y = [int(ledger[a, o, train, q][label]) for q in "12" for o in "OE"]
        for r in rows:
            check(
                r["train"] == train
                and int(r["positive"]) == sum(y)
                and int(r["negative"]) == 4 - sum(y)
            )
            check(r["fit"] == ("L2" if len(set(y)) == 2 else "MEAN_ONLY"))
            if len(set(y)) == 1:
                check(float(r["p_O"]) == float(r["p_E"]) == mean(y))
            check(abs(float(r["p_E"]) - float(r["p_O"]) - float(r["gain"])) < 1e-9)
        chosen = int(sum(float(r["gain"]) for r in rows) > 0)
        best = int(sum(y[1::2]) > sum(y[::2]))
        rule = int(float(ledger[a, "E", k, "1"]["rule_score"]) > 0)
        d = [
            int(ledger[a, "E", k, q][label]) - int(ledger[a, "O", k, q][label])
            for q in "12"
        ]
        for i, r in enumerate(rows):
            check(
                (r["choice"], r["best"], r["rule"])
                == ("OE"[chosen], "OE"[best], "OE"[rule])
            )
            check(int(r["actual"]) == d[i] and int(r["realized"]) == d[i] * chosen)
        for name, w in {
            "learned": chosen,
            "original": 0,
            "fixed_E": 1,
            "uniform": 0.5,
            "rule": rule,
            "train_best": best,
        }.items():
            outcomes[name].append((mean(d) * w, w * (min(d) < 0)))
        errors["zero"].append(d)
        errors["model"].append([d[i] - float(r["gain"]) for i, r in enumerate(rows)])
    for name, values in outcomes.items():
        p = stats["policies"][name]
        check(
            p["pp"] == 100 * mean(x for x, _ in values)
            and p["any_harm"] == mean(x for _, x in values)
        )
    for name, e in errors.items():
        mae = stats["mae_family_question"][name]
        check(
            abs(mae[0] - mean(abs(mean(x)) for x in e)) < 1e-9
            and abs(mae[1] - mean(abs(v) for x in e for v in x)) < 1e-9
        )


if __name__ == "__main__":
    verify()
