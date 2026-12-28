"""One-shot preregistered study. Selection never receives a hidden question."""

import sys
from collections import Counter
from pathlib import Path

from geo.studio.core002_patch import check
from geo.studio.rd4_interventions import arms
from scripts.bt_ablation import variants
from scripts.bt_infer import local, peers, search
from scripts.engine_v2_pool import pool
from scripts.engine_v2_width import write
from scripts.engine_v3_stats import holm, paired
from scripts.engine_v3_trial import select
from scripts.rd2_audit225 import read, store
from scripts.rd3_runner import file_hash, freeze


def draft(d):
    t = d["text"]
    p = pool(d)
    opts = p["options"]
    a = opts.get("A3", {})
    fixed = a["text"] if a.get("ranked") else t
    raw = arms(t, d["questions"])[1]["E06"]["text"]
    gap = variants(d).get("F13")
    return {
        "texts": {
            "A0": t,
            "A3": fixed,
            "rawA3": raw,
            "A7": opts[p["new"]]["text"],
            "V3": select(d)[0],
            "simple": fixed,
            "gap": gap,
        },
        "anchors": all(p["diagnosis"]["query_spans"]),
    }


def lock(root):
    cfg = read(root / "protocol-v2-r1.json")
    assert all(file_hash(root / "sealed" / k) == v for k, v in cfg["inputs"].items())
    if (root / "preregistration.json").exists():
        assert all(
            file_hash(Path(k)) == v
            for k, v in read(root / "preregistration.json")["hashes"].items()
        )
    return read(root / "sealed/design.json")


def prepare(root):
    docs = lock(root)
    for d in docs:
        f = d["id"] + ".json"
        if not (root / "stage" / f).exists():
            freeze(root / "stage", {f: draft(d)})
        print(f, flush=True)
    freeze(
        root,
        {
            "drafts-lock.json": {
                x["id"]: file_hash(root / "stage" / (x["id"] + ".json")) for x in docs
            }
        },
    )


def seal(root):
    designs = lock(root)
    locks = read(root / "drafts-lock.json")
    for d in designs:
        k = d["id"]
        f = k + ".json"
        assert file_hash(root / "stage" / f) == locks[k]
        z = read(root / "stage" / f)
        o = read(root / "ordinary" / f)["A2"]
        t = d["text"]
        versions = z["texts"] | {
            "rawGEO": o["text"],
            "GEO": o["text"] if o["state"] == "PASS" else t,
        }
        for name in ("rawA3", "rawGEO", "A7", "V3", "simple"):
            v = versions[name]
            passed = (
                z["anchors"]
                and t.split() != v.split()
                and check(t, v, d["questions"])[0] == "PASS"
            )
            versions["common-" + name] = v if passed else t
        freeze(root / "chosen", {f: versions})
    freeze(
        root,
        {
            "selection-lock.json": {
                x["id"]: file_hash(root / "chosen" / (x["id"] + ".json"))
                for x in designs
            }
        },
    )


def answers(root, model):
    docs = lock(root)
    pins = read(root / "selection-lock.json")
    assert len(pins) == len(docs) and all(
        file_hash(root / "chosen" / (k + ".json")) == h for k, h in pins.items()
    )
    labels = read(root / "sealed/hidden-local.json")
    out = root / model
    out.mkdir(exist_ok=True)

    def run(ask):
        count = Counter()
        for d in docs:
            k = d["id"]
            count[d["sector"]] += 1
            f = out / (k + ".json")
            small = model == "qwen25_15b"
            if f.exists() or (not small and count[d["sector"]] > 4):
                continue
            if (root / "STOP").exists():
                return
            versions = read(root / "chosen" / f.name)
            rows = []
            for i, ref in enumerate(labels[k]["hidden"][: 2 if small else 1]):
                memo = {}
                for a, t in versions.items():
                    if not t or (i or not small) and a not in ("A0", "A3"):
                        continue
                    if t not in memo:
                        other = peers(d, docs)
                        snap = search(t, other, ref)
                        result = ask(k, snap, ref)
                        from scripts.rd4_matrix421 import grade

                        fixed = search(t, other, ref, engine="GE-01")
                        result["fixed_hit"] = grade(
                            [
                                (fixed["roles"][j], s)
                                for j, s in fixed["parts"].items()
                                if fixed["roles"][j].startswith("T")
                            ],
                            ref,
                        )["hit"]
                        memo[t] = result
                    rows.append(
                        dict(
                            family=k,
                            topic=d["sector"],
                            role=i,
                            arm=a,
                            changed=int(t != d["text"]),
                            size="short" if len(d["text"]) <= 1000 else "long",
                            **memo[t],
                        )
                    )
            store(f, rows)
            print(model, k, len(rows), flush=True)

    local(root.parents[1], root, run, model)


def report(root, model):
    docs = lock(root)
    data = [r for p in sorted((root / model).glob("*.json")) for r in read(p)]
    idx = {(r["family"], r["role"], r["arm"]): r for r in data}
    assert len(idx) == len(data)
    main = model == "qwen25_15b"
    assert sum(r["arm"] == "A0" and not r["role"] for r in data) == (
        len(docs) if main else 24
    )
    groups = []
    for role, a in sorted({(r["role"], r["arm"]) for r in data}):
        for size in ["all", "long", "short"]:
            block = [
                r
                for r in data
                if r["role"] == role and r["arm"] == a and size in ("all", r["size"])
            ]
            if block:
                groups.append(
                    dict(
                        role=role,
                        arm=a,
                        size=size,
                        n=len(block),
                        **{
                            m: sum(r[m] for r in block)
                            for m in (
                                "changed",
                                "hit",
                                "fixed_hit",
                                "correct",
                                "adopted",
                                "parsed",
                            )
                        },
                    )
                )
    stats = []
    for name, role, a, b, m in [
        ("H1", 0, "A3", "A0", "adopted"),
        ("H2", 0, "A3", "A0", "correct"),
        ("H3", 1, "A3", "A0", "adopted"),
        ("H4", 0, "rawA3", "gap", "adopted"),
    ]:
        for parsed in [False, True]:
            diff = []
            for d in docs:
                x, y = [idx.get((d["id"], role, z)) for z in [a, b]]
                if x and y and (not parsed or x["parsed"] and y["parsed"]):
                    diff.append(x[m] - y[m])
            if diff:
                stats.append(
                    dict(name=name, parsed=int(parsed), holm=None, **paired(diff))
                )
    holm([z for z in stats if not z["parsed"] and z["name"] != "H1"])
    write(root / (model + "-paired.csv"), stats)
    write(root / (model + "-summary.csv"), groups)
    write(
        root / (model + "-scores.csv"),
        [{k: v for k, v in z.items() if k != "request"} for z in data],
    )
    print(stats)


if __name__ == "__main__":
    root = Path(sys.argv[1])
    if sys.argv[2] == "prepare":
        prepare(root)
    elif sys.argv[2] == "seal":
        seal(root)
    else:
        model = sys.argv[2]
        answers(root, model)
        report(root, model)
