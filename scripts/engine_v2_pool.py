"""Build the V2 research pool from design inputs only, with independent sealed holdout."""

import sys
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.studio.core002_patch import check
from geo.studio.pool_v2 import additions, diagnose
from geo.studio.rd4_interventions import arms
from geo.studio.rd4_workbench import eligible
from scripts.core002_pool import design_values, select, span_for
from scripts.rd2_audit225 import read, store
from scripts.rd3_runner import file_hash, freeze


def pool(doc):
    t, qs = doc["text"], doc["questions"]
    _, ed = arms(t, qs)
    anchors = [next((x["text"] for x in eligible(t, [q])["choices"]), None) for q in qs]
    initial = design_values(t, qs, anchors)
    options = {
        "A0": {
            "text": t,
            "ranked": True,
            "delta": [0] * 4,
            "cost": 0,
            "sha": fingerprint(t),
            "operation": None,
            "gate": "PASS",
            "wp": "PASS",
        }
    }
    seen = {t}

    def add(k, v, op):
        if v in seen:
            return
        seen.add(v)
        g, r, w = check(t, v, qs)
        a, b, s = span_for(t, v)
        options[k] = {
            "text": v,
            "operation": op,
            "sha": fingerprint(v),
            "gate": g,
            "why": r,
            "wp": w,
            "cost": (b - a + len(s)) / len(t),
            "ranked": bool(
                g == w == "PASS" and all(anchors) and t.split() != v.split()
            ),
            "delta": [
                y - x
                for x, y in zip(initial, design_values(v, qs, anchors), strict=True)
            ],
        }

    for a, b in [("A3", "E06"), ("A6", "E18")]:
        add(a, ed[b]["text"], "OP_03B")
    old = select(options, "conservative")
    for z in additions(t, qs):
        add(z["name"], z["text"], z["operation"])
    for j, q in enumerate(qs):
        if not anchors[j]:
            continue
        z = eligible(t, [q])["choices"][0]
        x, y = z["block_span"]
        if (
            t.count(t[x:y]) == 1
            and q not in t
            and t[x:y] != z["text"]
            and len(t[x:y]) <= 900
        ):
            add(
                "paragraph" + str(j),
                t[:x] + "\n\n问：" + q + "\n答：" + t[x:y] + "\n\n" + t[y:],
                "OP_03B",
            )
    return {
        "id": doc["id"],
        "old": old,
        "new": select(options, "conservative"),
        "options": options,
        "diagnosis": diagnose(t, qs),
    }


def main(root):
    v1 = next(root.parents[1].glob("GEO-ENGINE-V1/03*/sealed/design.json"))
    info = read(root / "pretrain-isolation.json")
    design = root / "sealed/design.json"
    if file_hash(design) != info["hashes"]["design.json"]:
        raise ValueError("holdout drift")
    counts = Counter()
    parts = {}
    for d in read(design):
        k = d["sector"]
        counts[k] += 1
        parts[d["id"]] = "calibration" if counts[k] <= 5 else "test"
    protocol = {
        "split": parts,
        "inputs": info["hashes"],
        "old": file_hash(v1),
        "code": {
            k: file_hash(Path(k))
            for k in ["scripts/engine_v2_pool.py", "src/geo/studio/pool_v2.py"]
        },
        "source": "DRCD_training.json b944790de5af02c5fbb7cd9cb1473d27d169eebf CC BY-SA 3.0, official training split, new to this project after local exclusions, pretraining overlap unknown",
        "primary": "First hidden natural question. GE-02 paragraph 256, two cyclic same-sector peers, qwen25_15b, seed 137 temp 0, 165 tokens. Strict alias and adoption per rd4_score471. Parse errors zero. A7 vs A0 and A4 for both outcomes, paired family bootstrap 5000 seed 42026, two-sided exact signs Holm four. No online use.",
        "arms": "A0 unchanged. A1 plain and A2 GEO Qwen first eligible slot raw and gated separately. A3 E06. A4 old conservative on E06/E18. A5 V1 shadow as in engine_trial. A6 two-part ridge logistic change probability x signed conditional mean with 0.02 cost on supported arms. A7 conservative expanded. A8 two-slot if gated nonnegative otherwise A7. A9 retrospective best observed safe arms, ties original. First two per sector vector subset and second hidden question where available exploratory. Gate failures revert. No test tuning. 95 previous are replay only.",
    }
    freeze(root, {"protocol-v2-r1.json": protocol})
    folder = root / "pool1"
    folder.mkdir(exist_ok=True)
    for f in (v1, design):
        for d in read(f):
            dest = folder / (d["id"] + ".json")
            if not dest.exists():
                store(dest, pool(d))
            print(d["id"], flush=True)
    freeze(
        root,
        {
            "pools-lock.json": {
                p.stem: file_hash(p) for p in sorted(folder.glob("*.json"))
            }
        },
    )


if __name__ == "__main__":
    main(Path(sys.argv[1]))
