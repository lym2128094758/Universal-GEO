"""Offline response generation. Design choices frozen before opening evaluation labels."""

import os
import sys
from pathlib import Path

from geo.build_lab.mvp_engine import profile, prompt, retrieve
from geo.studio.core002_patch import check, replay
from geo.studio.engine_constraints import validated_edit
from geo.studio.engine_shadow import features, load, predict
from geo.studio.rd4_workbench import draft_prompt, eligible, strict
from scripts.core002_generate import cached
from scripts.engine_trial import controls
from scripts.rd2_audit225 import read, store
from scripts.rd3_runner import file_hash, freeze
from scripts.rd4_matrix421 import grade, split
from scripts.rd4_models441 import serial
from scripts.rd4_score471 import score


def runs(root, mode):
    prior = root.parents[1] / "GEO-AUTONOMOUS-RD-004"
    modeldir = next(root.parents[1].glob("GEO-ENGINE-V1/02*/model-v2"))
    protocol = read(root / "protocol-v2-r1.json")
    design = root / "sealed/design.json"
    if file_hash(design) != protocol["inputs"]["design.json"]:
        raise ValueError("design drift")
    docs = [d for d in read(design) if protocol["split"][d["id"]] == "test"]
    pins = read(prior / "protocols/RD4-P1/model_manifest.json")
    weights = Path(os.environ["GEO_MVP_SMALL_MODEL"])

    def process(m, client):
        if m != "qwen25_15b":
            return
        folder = root / mode
        folder.mkdir(exist_ok=True)
        if mode == "answers":
            lock = read(root / "choices-lock.json")
            for k, h in lock.items():
                if file_hash(root / "choices" / (k + ".json")) != h:
                    raise ValueError("selection drift")
            f = root / "sealed/hidden-local.json"
            if file_hash(f) != protocol["inputs"][f.name]:
                raise ValueError("label drift")
            refs = read(f)
        for d in docs:
            k = d["id"]
            t = d["text"]
            qs = d["questions"]
            dest = folder / (k + ".json")
            if dest.exists():
                continue
            if (root / "STOP").exists():
                break
            if mode == "ordinary":
                job = eligible(t, qs)
                result = {}
                for key, method in [("A1", "plain"), ("A2", "geo")]:
                    if not job["choices"]:
                        result[key] = {"state": "NO_SLOT", "text": t}
                        continue
                    u = job["choices"][0]
                    receipt = cached(
                        root,
                        client,
                        pins[m],
                        method,
                        draft_prompt(job, {"index": 0}, method),
                        256,
                        k,
                    )
                    raw = receipt["raw"]
                    body = t
                    state = "INVALID"
                    try:
                        v = strict(raw)
                        if (
                            receipt["finish"] == "stop"
                            and set(v) == {"text"}
                            and isinstance(v["text"], str)
                        ):
                            a, b = u["span"]
                            body = t[:a] + v["text"] + t[b:]
                            if body == t:
                                state = "UNCHANGED"
                            else:
                                state = "UNPROVEN"
                                patch = validated_edit(t, u, raw)
                                if (
                                    replay(t, patch) == body
                                    and check(t, body, qs)[0] == "PASS"
                                ):
                                    state = "PASS"
                    except (TypeError, ValueError, KeyError, RecursionError):
                        pass
                    result[key] = {
                        "text": body,
                        "state": state,
                        "request": receipt["key"],
                    }
                store(dest, result)
            elif mode == "answers":
                ds = read(root / "choices" / dest.name)
                grp = [x for x in docs if x["sector"] == d["sector"]]
                i = grp.index(d)
                peers = {f"C{j}": grp[(i + j + 1) % len(grp)]["text"] for j in range(2)}
                rows = []
                for role, ref in enumerate(refs[k]["hidden"][:2]):
                    for key, body in ds["texts"].items():
                        if role and key not in ("A0", "A3", "A4", "A7", "A8"):
                            continue
                        snap = retrieve(
                            profile("GE-02", budget=256, competitor_count=2),
                            ref["query"],
                            split(body) | peers,
                        )
                        snap.setdefault("condition", "positive")
                        receipt = cached(
                            root,
                            client,
                            pins[m],
                            "answer",
                            prompt(ref["query"], snap),
                            165,
                            k,
                        )
                        z = score(receipt["raw"], receipt["finish"], snap, ref)
                        result = grade(
                            [
                                (snap["roles"][j], s)
                                for j, s in snap["parts"].items()
                                if snap["roles"][j].startswith("T")
                            ],
                            ref,
                        )
                        rows.append(
                            {
                                "arm": key,
                                "role": role,
                                "request": receipt["key"],
                                "hit": result["hit"],
                                "conditional": result["conditional"],
                                **{
                                    a: z[a]
                                    for a in (
                                        "correct",
                                        "adopted",
                                        "parsed",
                                        "scope",
                                        "fact",
                                    )
                                },
                            }
                        )
                store(dest, rows)
            print(mode, k, flush=True)

    if mode in ("ordinary", "answers"):
        serial(prior, weights, process)
        return
    if mode != "choices":
        raise ValueError("unknown stage")
    import numpy as np
    from sklearn.linear_model import LogisticRegression, Ridge
    from sklearn.preprocessing import StandardScaler

    prev = load(modeldir / "model.json", read(modeldir / "training.json")["model"])
    data = read(modeldir / "snapshot.json")
    scaler = StandardScaler()
    x = scaler.fit_transform([z["features"] for z in data])
    y = np.array([z["target"] for z in data])
    change = LogisticRegression(C=0.2, max_iter=2000).fit(x, y != 0)
    magnitude = Ridge(alpha=12).fit(x[y != 0], y[y != 0])
    locks = read(root / "pools-lock.json")
    folder = root / "choices"
    folder.mkdir(exist_ok=True)
    for d in docs:
        k = d["id"]
        t = d["text"]
        qs = d["questions"]
        fn = root / "pool1" / (k + ".json")
        if file_hash(fn) != locks[k]:
            raise ValueError("pool drift")
        p = read(fn)
        opts = p["options"]
        old = {a: opts.get(a, opts["A0"] | {"ranked": False}) for a in ["A3", "A6"]}
        for row in old.values():
            row["executable"] = row["ranked"]
        v1 = controls(
            d,
            {
                "pool": old,
                "choices": {"rule": "A0", "conservative": p["old"], "random": "A0"},
            },
            prev,
        )["model"]
        values = {"A0": 0.0}
        for a, row in old.items():
            if row["ranked"] and min(row["delta"]) >= 0:
                feat = features(t, qs, row["text"], a)
                try:
                    predict(prev, feat)
                except ValueError:
                    continue
                v = scaler.transform([feat])
                values[a] = float(
                    change.predict_proba(v)[0, 1] * magnitude.predict(v)[0]
                    - 0.02 * row["cost"]
                )
        combo = opts.get("two_slots")
        chosen = {
            "A0": "A0",
            "A3": "A3" if opts.get("A3", {}).get("ranked") else "A0",
            "A4": p["old"],
            "A5": v1,
            "A6": max(values, key=values.get),
            "A7": p["new"],
            "A8": "two_slots"
            if combo and combo["ranked"] and min(combo["delta"]) >= 0
            else p["new"],
        }
        texts = {a: opts[n]["text"] for a, n in chosen.items()}
        for a, z in read(root / "ordinary" / fn.name).items():
            texts["raw" + a] = z["text"]
            texts[a] = z["text"] if z["state"] == "PASS" else t
            chosen[a] = z["state"]
        freeze(folder, {fn.name: {"texts": texts, "choices": chosen, "values": values}})
    freeze(
        root,
        {
            "choices-lock.json": {
                d["id"]: file_hash(folder / (d["id"] + ".json")) for d in docs
            }
        },
    )


if __name__ == "__main__":
    runs(Path(sys.argv[1]), sys.argv[2])
