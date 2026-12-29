"""Rebuild every frozen result from the locally authorized evidence. No generation."""

import csv
import json
import sys
from collections import Counter
from itertools import groupby
from pathlib import Path

from scipy.stats import binomtest

from geo.build_lab.mvp_engine import prompt
from geo.build_strategy import fingerprint
from scripts.bt_infer import peers, search
from scripts.fix001_trial import cohort, dirs, frozen
from scripts.rd2_audit225 import read
from scripts.rd4_matrix421 import grade
from scripts.rd4_score471 import score


def table(p):
    with p.open(encoding="utf-8-sig", newline="") as f:
        return list(csv.DictReader(f))


def pair(a, b):
    if len(a) != len(b) or set(a) != set(b):
        raise ValueError("unpaired")
    d = Counter(a[k] - b[k] for k in a)
    w, l = d[1], d[-1]
    return (
        len(a),
        sum(a.values()),
        sum(b.values()),
        w,
        l,
        d[0],
        binomtest(w, w + l, 0.5).pvalue if w + l else 1.0,
    )


def summaries(public):
    records = table(public / "fix09-scores.csv")
    effects = table(public / "fix09-effects.csv")
    keys = {(s["cohort"], s["role"], s["arm"], s["family"]): s for s in records}
    assert len(keys) == len(records)
    sides = {}
    for (name, role, arm), rs in groupby(sorted(keys), lambda k: k[:3]):
        sides[name, role, arm] = [keys[r] for r in rs]
    for row in effects:
        name, role, arm, metric = (row[k] for k in ("cohort", "role", "arm", "metric"))

        def vals(a, metric=metric, name=name, role=role):
            return {
                r["family"]: int(r[metric])
                for r in sides[name, role, a]
                if r[metric] != ""
            }

        x = pair(vals("B8"), vals(arm))
        assert x[:6] == tuple(
            int(row[k]) for k in ("n", "left", "right", "wins", "losses", "ties")
        )
        assert abs(x[6] - float(row["p"])) < 1e-12
        assert abs(100 * (x[1] - x[2]) / x[0] - float(row["pp"])) < 1e-12
    return len(records), len(effects), keys


def audit(root, pub, out):
    size, comparisons, keys = summaries(pub)
    counts = Counter()
    for p in dirs(root):
        name = cohort(p)
        docs = frozen(p)
        labels = read(p / "sealed/hidden-local.json")
        version = read(p / "preregistration.json")["model"]["qwen25_15b"]
        stored = {}
        request_ids = {}
        for d in docs:
            k = d["id"]
            f = k + ".json"
            record = read(p / "chosen" / f)
            refs = labels[k]["hidden"][:2]
            variants = record["versions"]
            proof = {
                r["text"]: r for r in record["preview"]["candidates"] if r["eligible"]
            }
            assert variants["B8"] in proof and variants["B0"] == d["text"]
            other = peers(d, docs)
            memo = {}
            for row in read(p / "qwen25_15b" / f):
                role = int(row["role"])
                ref = refs[role]
                v = variants[row["arm"]]
                req = row["request"]
                if (role, v) not in memo:
                    if req not in stored:
                        receipt = read(p / "cache" / (req + ".json"))
                        sig = fingerprint(
                            json.dumps(
                                [version, "answer", receipt["prompt"], 165, 137, 0],
                                ensure_ascii=False,
                            )
                        )
                        assert (
                            sig == req == receipt["key"]
                            and receipt["model_version"] == version
                        )
                        assert fingerprint(receipt["prompt"]) == receipt["prompt_hash"]
                        stored[req] = receipt
                    receipt = stored[req]
                    snap = search(v, other, ref)
                    assert receipt["prompt"] == prompt(ref["query"], snap)
                    z = score(receipt["raw"], receipt["finish"], snap, ref)
                    parts = [
                        (snap["roles"][i], s)
                        for i, s in snap["parts"].items()
                        if snap["roles"][i].startswith("T")
                    ]
                    g = grade(parts, ref)
                    memo[role, v] = (req, z, g)
                req2, z, g = memo[role, v]
                assert req2 == req
                x = keys.pop((name, str(role), row["arm"], k))
                assert int(x["changed"]) == int(v != d["text"])
                assert int(x["recommendable"]) == int(v in proof)
                anon = int(x["request_id"])
                assert request_ids.setdefault(req, anon) == anon
                for met in ("correct", "adopted", "parsed"):
                    assert int(x[met]) == row[met] == int(z[met])
                for met, ref_met in (("hit", "hit"), ("complete", "joint")):
                    assert (
                        (None if x[met] == "" else int(x[met]))
                        == row[met]
                        == g[ref_met]
                    )
                counts["scores"] += 1
            counts["families"] += 1
        assert len(set(request_ids.values())) == len(stored)
        counts["answer_requests"] += len(stored)
    assert not keys and counts["scores"] == size
    result = dict(counts, comparisons=comparisons, original_requests_replayed=True)
    (out / "fix09-verify.json").write_text(
        json.dumps(result, indent=2) + "\n", encoding="utf8"
    )
    print(result)


if __name__ == "__main__":
    audit(*map(Path, sys.argv[1:]))
