"""Validate response binding, recover fresh scores, paired uncertainty and family-level comparisons."""

import sys
from collections import Counter, defaultdict
from math import comb, sqrt
from pathlib import Path

import numpy as np

from geo.build_lab.mvp_engine import profile, prompt, retrieve
from geo.build_strategy import fingerprint
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash
from scripts.rd4_matrix421 import grade, split
from scripts.rd4_score471 import score


def paired(x):
    if not len(x):
        raise ValueError("empty")
    a = np.array(x, dtype=float)
    n = len(a)
    win = int(sum(a > 0))
    loss = int(sum(a < 0))
    b = win + loss
    p = min(1, 2 * sum(comb(b, j) for j in range(min(win, loss) + 1)) / 2**b)
    rng = np.random.default_rng(73027)
    ci = np.quantile(rng.choice(a, (10000, n)).mean(axis=1), [0.025, 0.975])
    return {
        "n": n,
        "win": win,
        "loss": loss,
        "tie": n - b,
        "delta": a.mean(),
        "low": ci[0],
        "high": ci[1],
        "p": p,
        "mde80": (1.96 + 0.842) * sqrt(b) / n if b else None,
    }


def holm(rows):
    last = 0
    for i, r in enumerate(sorted(rows, key=lambda z: z["p"])):
        last = max(last, min(1, (len(rows) - i) * r["p"]))
        r["holm"] = last


def analyze(root, out):
    out.mkdir(exist_ok=True, parents=True)
    cfg = read(root / "V3-protocol.json")
    assert all(file_hash(root / "sealed" / k) == h for k, h in cfg["inputs"].items())
    docs = read(root / "sealed/design.json")
    labels = read(root / "sealed/hidden-local.json")
    index = defaultdict(dict)
    allrows = []
    cost = defaultdict(Counter)
    ids = {}
    panel = []
    pins = read(
        root.parents[1] / "GEO-AUTONOMOUS-RD-004/protocols/RD4-P1/model_manifest.json"
    )
    seen = Counter()
    for d in docs:
        k = d["id"]
        s = d["sector"]
        seen[s] += 1
        f = root / "choices3" / (k + ".json")
        assert file_hash(f) == cfg["choices"][k]
        arms = read(f)["texts"]
        g = [x for x in docs if x["sector"] == s]
        i = g.index(d)
        peers = {f"C{j}": g[(i + j + 1) % len(g)]["text"] for j in range(2)}
        if seen[s] <= 2:
            panel += read(root / "panel3" / f.name)
        for model, folder in [("qwen25_15b", "answers3"), ("qwen3_8b", "answers8")]:
            if folder == "answers8" and seen[s] > 2:
                continue
            recs = read(root / folder / f.name)
            refs = labels[k]["hidden"][: 1 if folder == "answers8" else 2]
            assert len(recs) == len(arms) * len(refs)
            for r in recs:
                a = r["arm"]
                role = r["role"]
                ref = refs[role]
                body = arms[a]
                snap = retrieve(
                    profile("GE-02", budget=256, competitor_count=2),
                    ref["query"],
                    split(body) | peers,
                )
                snap.setdefault("condition", "positive")
                z = read(root / "cache" / (r["request"] + ".json"))
                assert (
                    z["key"] == r["request"]
                    and z["model_version"] == pins[model]
                    and fingerprint(prompt(ref["query"], snap)) == z["prompt_hash"]
                )
                y = score(z["raw"], z["finish"], snap, ref)
                u = grade(
                    [
                        (snap["roles"][j], x)
                        for j, x in snap["parts"].items()
                        if snap["roles"][j].startswith("T")
                    ],
                    ref,
                )
                assert (
                    all(
                        y[x] == r[x]
                        for x in ("correct", "adopted", "parsed", "scope", "fact")
                    )
                    and u["hit"] == r["hit"]
                )
                assert k not in index[model, role, a]
                row = dict(
                    model=model,
                    role=role,
                    arm=a,
                    family=k,
                    topic=s,
                    changed=int(body != d["text"]),
                    request=ids.setdefault(z["key"], len(ids)),
                    **{
                        x: int(r[x])
                        for x in ("correct", "adopted", "parsed", "fact", "hit")
                    },
                    complete=u["context"],
                    conditional=u["conditional"],
                )
                index[model, role, a][k] = row
                allrows.append(row)
    for p in (root / "cache").glob("*.json"):
        z = read(p)
        cost[
            z["kind"],
            next((m for m, x in pins.items() if x == z["model_version"]), "other"),
        ].update(requests=1, seconds=z["elapsed"], tokens=z["usage"]["total_tokens"])
    write(
        out / "cost.csv",
        [dict(stage=a, model=m, **v) for (a, m), v in sorted(cost.items())],
    )
    write(out / "scores.csv", allrows)
    summary = []
    for (m, role, a), group in sorted(index.items()):
        summary.append(
            dict(
                model=m,
                role=role,
                arm=a,
                n=len(group),
                **{
                    x: sum(r[x] for r in group.values())
                    for x in ("changed", "hit", "parsed", "correct", "adopted", "fact")
                },
            )
        )
    write(out / "outcomes.csv", summary)
    main = []
    others = []
    topics = []
    for model, role in [("qwen25_15b", 0), ("qwen25_15b", 1), ("qwen3_8b", 0)]:
        for a, b in cfg["comparisons"]:
            u = index[model, role, a]
            v = index[model, role, b]
            assert u.keys() == v.keys()
            for metric in ["adopted", "correct"]:
                keys = sorted(u)
                delta = [u[k][metric] - v[k][metric] for k in keys]
                subset = [
                    x
                    for k, x in zip(keys, delta, strict=True)
                    if u[k]["parsed"] and v[k]["parsed"]
                ]
                row = dict(
                    model=model,
                    role=role,
                    arm=a,
                    control=b,
                    metric=metric,
                    **paired(delta),
                    parsed_n=len(subset),
                    parsed_delta=np.mean(subset) if subset else None,
                )
                if model == "qwen25_15b" and role == 0:
                    assert len(keys) == 180
                    main.append(row)
                    for topic in sorted(seen):
                        sub = [
                            x
                            for k, x in zip(keys, delta, strict=True)
                            if u[k]["topic"] == topic
                        ]
                        topics.append(
                            dict(
                                topic=topic,
                                arm=a,
                                control=b,
                                metric=metric,
                                **paired(sub),
                            )
                        )
                else:
                    others.append(row)
    holm(main)
    write(out / "paired.csv", main)
    write(out / "secondary.csv", others)
    write(out / "topics.csv", topics)
    assert (
        len(panel) == 360
        and len({(z["family"], z["engine"], z["arm"]) for z in panel}) == 360
    )
    write(out / "panel.csv", panel)
    print(len(allrows), len(ids), len(panel))


if __name__ == "__main__":
    analyze(*map(Path, sys.argv[1:]))
