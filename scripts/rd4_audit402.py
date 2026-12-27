"""Independent matched-pair audit of RD3. Never trusts a marginal total as a pair."""

import argparse
import hashlib
from collections import Counter, defaultdict
from math import comb
from pathlib import Path

import numpy as np

from scripts.rd2_audit225 import read, store


def table(pairs, seed=402):
    if not pairs or any(a not in (0, 1) or b not in (0, 1) for a, b in pairs):
        raise ValueError("Missing or nonbinary outcome")
    counts = Counter(pairs)
    w = counts[0, 1]
    l = counts[1, 0]
    k = w + l
    n = len(pairs)
    p = min(1.0, 2 * sum(comb(k, i) for i in range(min(w, l) + 1)) / 2**k)
    rng = np.random.default_rng(seed)
    sample = rng.multinomial(n, [w / n, l / n, (n - k) / n], size=5000)
    return {
        "n": n,
        "wins": w,
        "losses": l,
        "both": counts[1, 1],
        "neither": counts[0, 0],
        "before": counts[1, 1] + l,
        "after": counts[1, 1] + w,
        "delta": (w - l) / n,
        "ci": np.quantile((sample[:, 0] - sample[:, 1]) / n, [0.025, 0.975]).tolist(),
        "p": p,
        "discordant_win_fraction": w / k if k else None,
    }


def holm(rows):
    previous = 0
    for index, row in enumerate(sorted(rows, key=lambda x: x["p"])):
        previous = max(previous, min(1, (len(rows) - index) * row["p"]))
        row["holm"] = previous


def reconstruct(doc, r):
    t = doc["text"]
    if r["family"] != doc["family"] or r["retained"] != t:
        raise ValueError("Wrong parent")
    c = next((x for x in r["options"] if x["operation"] == r["selected"]), None)
    if not c or c["operation"] != "OP_03B" or c["verdict"] != "PASS":
        return None
    units = [u for u in r["report"]["units"] if u["id"] in c["evidence"]]
    if len(units) != 1:
        raise ValueError("Ambiguous evidence link")
    u = units[0]
    a, b = u["span"]
    src = t[a:b]
    q = doc["queries"][0].removeprefix("根据文章，")
    patch = "\n\n问：" + q + "\n答：" + src + "\n\n"
    digest = hashlib.sha256(t.encode()).hexdigest()
    if not (
        c["source"] == doc["source"] == digest
        and c["bytes"] == u["bytes"] == [len(t[:a].encode()), len(t[:b].encode())]
        and u["text"] == src
        and not u["unresolved"]
        and c["text"] == t[:a] + patch + t[b:]
        and c["patch"] == {"start": a, "end": b, "before": src, "after": patch}
    ):
        raise ValueError("Non-replayable source")
    return u


def main(old, out):
    out.mkdir(exist_ok=True, parents=True)
    seen = set()
    pairs = []
    mismatches = []
    for cohort in ("rd3", "transfer"):
        primary = cohort == "rd3"
        docs = read(
            old
            / (
                "BUILD-317/corpus-local.json"
                if primary
                else "BUILD-401/source-local.json"
            )
        )
        labels = read(
            old
            / (
                "BUILD-317/labels-local.json"
                if primary
                else "BUILD-401/reference-local.json"
            )
        )
        data = read(
            old
            / (
                "BUILD-361/ablation/observations-local.json"
                if primary
                else "BUILD-401/outcomes-local.json"
            )
        )
        index = defaultdict(dict)
        for row in data:
            k = row["family"]
            arm = "all" if primary else row["arm"]
            if arm in index[k]:
                raise ValueError("Duplicate assignment")
            index[k][arm] = row
        if set(index) != set(labels) or len(index) != len(docs):
            raise ValueError("Missing observations")
        for i, doc in enumerate(docs):
            k = doc["family"]
            if k in seen:
                raise ValueError("Repeated family")
            seen.add(k)
            row = index[k]
            refs = labels[k]
            if primary:
                job = read(old / f"BUILD-327/jobs/{i:05}.json")["result"]
                u = reconstruct(doc, job)
                edited = u is not None
                obs = row["all"]["observation"]
                vs = [
                    {**obs[a], "second": obs.get(a + "_other", {}).get("hit")}
                    for a in ("original", "qa")
                ]
                if edited and u["text"] != refs[0]["fact"]:
                    lab = refs[0]
                    x, y = lab["source_span"]
                    assert doc["text"][x:y] == lab["fact"]
                    matches = [
                        s for s in job["report"]["units"] if lab["anchor"] in s["text"]
                    ]
                    mismatch = {
                        "family": k,
                        "title": doc["title"],
                        "question": lab["query"],
                        "selected": u["text"],
                        "expected": lab["fact"],
                        "chosen_section": u["section"],
                        "label_section": next(
                            (v["section"] for v in matches if v["span"] == [x, y]), None
                        ),
                        "candidates": len(matches),
                        "overlap": lab["anchor"],
                        "gold_error": None,
                        "multiple_correct": None,
                        "qualifiers": u["qualifiers"],
                        "span": [u["span"], [x, y]],
                    }
                    mismatches.append(mismatch)
            else:
                vs = [row["original"], row["sentence"]]
                edited = vs[1]["edited"]
            for j, field in enumerate(("hit", "context", "second")):
                a, b = (v[field] for v in vs)
                if (a is None) != (b is None) or (a is None) != (
                    j == 2 and len(refs) < 2
                ):
                    raise ValueError("Asymmetric missing pair")
                if not edited and a != b:
                    raise ValueError("Fallback changed")
                pairs.append(
                    {
                        "family": k,
                        "cohort": cohort,
                        "field": field,
                        "edited": edited,
                        "sector": doc["sector"],
                        "length": "<2000"
                        if len(doc["text"]) < 2000
                        else "2000-7999"
                        if len(doc["text"]) < 8000
                        else "8000+",
                        "kind": refs[int(j == 2)]["kind"] if a is not None else None,
                        "a": a,
                        "b": b,
                    }
                )
    main = []
    strata = []
    for cohort in ("rd3", "transfer"):
        for field in ("hit", "context", "second"):
            rows = [r for r in pairs if r["cohort"] == cohort and r["field"] == field]
            valid = [r for r in rows if r["a"] is not None]
            stats = table([(r["a"], r["b"]) for r in valid])
            main.append(
                {
                    "cohort": cohort,
                    "field": field,
                    "missing": len(rows) - len(valid),
                    "edited": sum(r["edited"] for r in valid),
                    **stats,
                }
            )
            for key in ("sector", "kind", "length"):
                for value in sorted({r[key] for r in valid}):
                    strata.append(
                        {
                            "cohort": cohort,
                            "field": field,
                            "key": key,
                            "value": value,
                            **table(
                                [(r["a"], r["b"]) for r in valid if r[key] == value]
                            ),
                        }
                    )
    holm(main)
    store(out / "paired-local.json", pairs)
    store(out / "mismatches-local.json", mismatches)
    store(out / "aggregate.json", main)
    store(out / "strata.json", strata)
    print(
        [(r["n"], r["wins"], r["losses"], r["before"], r["after"]) for r in main],
        len(mismatches),
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("previous", type=Path)
    p.add_argument("out", type=Path)
    a = p.parse_args()
    main(a.previous, a.out)
