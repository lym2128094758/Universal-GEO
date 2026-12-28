"""Family-blocked exploratory QED analyses and source-pointer control."""

import sys
from collections import defaultdict
from pathlib import Path
from statistics import mean

import numpy as np

from geo.application.hybrid_retrieval import tokenize
from geo.studio.engine_v4_layout import qed
from geo.studio.rd4_interventions import arms
from scripts.bt_infer import local, peers, search
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import read
from scripts.rd3_runner import freeze


def follow(base, dest):
    root = next(base.glob("GEO-ENGINE-V2/10_*"))
    cfg = read(root / "protocol-v2-r1.json")
    docs = [
        d for d in read(root / "sealed/design.json") if cfg["split"][d["id"]] == "test"
    ]
    selected = read(dest / "designs-local.json")
    supplement = {}
    for d in docs:
        k = d["id"]
        if k not in selected:
            continue
        t = d["text"]
        job, _ = arms(t, d["questions"])
        a, b = job["choices"][0]["span"]
        supplement[k] = selected[k]["fixed"].replace(
            "答：" + t[a:b], f"答：{t[a:b]}（见原文字符区间 [{a},{b})）", 1
        )
    freeze(dest, {"pointer-local.json": supplement})
    labels = read(root / "sealed/hidden-local.json")

    def run(ask):
        rows = []
        for d in docs:
            k = d["id"]
            if k not in selected:
                continue
            refs = labels[k]["design"] + labels[k]["hidden"][:2]
            saved = {(r["arm"], r["role"]): r for r in read(dest / (k + ".json"))}
            for arm, body in (selected[k] | {"pointer": supplement[k]}).items():
                for j, ref in enumerate(refs):
                    s = search(body, peers(d, docs), ref)
                    parts = [
                        v
                        for i, v in s["parts"].items()
                        if s["roles"][i].startswith("T")
                    ]
                    z = saved.get((arm, j))
                    if not z:
                        z = qed(body, ref["query"], ref["fact"], s)
                        if j >= 2:
                            z.update(ask(k, s, ref))
                    other = refs[1 if j == 0 else 0]["fact"]
                    comp = sum(
                        len(tokenize(v))
                        for v in parts
                        if other in v and ref["fact"] not in v
                    )
                    pre = search(body, peers(d, docs), ref, engine="GE-01")
                    rank = qed(body, ref["query"], ref["fact"], pre)["rank"]
                    rows.append(
                        {
                            "family": k,
                            "role": j,
                            "arm": arm,
                            "rank": z["rank"],
                            "fixed_order_rank": rank,
                            "hit": z["hit"],
                            "adopted": z.get("adopted"),
                            "correct": z.get("correct"),
                            "competing_tokens": comp,
                            "displaced": int(
                                not z["hit"] and saved["original", j]["hit"]
                            ),
                            "joint": int(
                                bool(z["hit"] and any(other in p for p in parts))
                            ),
                            "relative": z["relative"],
                            "occupancy": z["occupancy"],
                            "span": z["span"],
                            "distance": z["related_distance"],
                            "question_gap": z["qa_distance"],
                            "readability_proxy": len(body) / max(1, body.count("。")),
                        }
                    )
        write(dest / "proximity.csv", rows)
        stats = []
        for j in (2, 3):
            for key in (
                "relative",
                "distance",
                "question_gap",
                "span",
                "occupancy",
                "hit",
                "competing_tokens",
                "displaced",
                "joint",
            ):
                data = defaultdict(list)
                for r in rows:
                    if r["role"] == j and r[key] is not None:
                        data[r["family"]].append((r[key], r["adopted"]))
                pairs = []
                for vals in data.values():
                    a, b = np.array(vals).T
                    if np.std(a) > 1e-10 and np.std(b) > 1e-10:
                        pairs.append(float(np.corrcoef(a, b)[0, 1]))
                ci = (
                    np.quantile(
                        np.random.default_rng(137)
                        .choice(pairs, (10000, len(pairs)))
                        .mean(axis=1),
                        [0.025, 0.975],
                    )
                    if pairs
                    else (None, None)
                )
                stats.append(
                    {
                        "role": j,
                        "feature": key,
                        "variable_families": len(pairs),
                        "within_r": mean(pairs) if pairs else None,
                        "low": ci[0],
                        "high": ci[1],
                    }
                )
        write(dest / "associations.csv", stats)

    local(base, dest, run)


if __name__ == "__main__":
    follow(*map(Path, sys.argv[1:]))
