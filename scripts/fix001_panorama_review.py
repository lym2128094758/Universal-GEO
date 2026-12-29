"""FIX-13 selection and independent two-direction scorecards for local examples."""

import os
import sys
import time
from collections import Counter
from pathlib import Path

from geo.studio.fix001_review import VERSION, ask, digest, evaluate
from scripts.rd3_runner import file_hash
from scripts.rd4_models441 import serial
from scripts.v4_machine_review import put, read

RULE = "FIX13.1 F first four per topic, G first two per topic. First occurrence of each missing outcome supplements the 30 examples. Selection for display only."
REVIEW = ("B8", "B1", "rawGEO")
ARMS = ("B0", "B1", "rawGEO", "R1", "B3", "B8")
CATEGORIES = (
    "固定短答改善",
    "修复版改善",
    "与固定短答持平",
    "修复版优于短答",
    "短答优于修复版",
    "普通 GEO 优于修复版",
    "跨问题负迁移",
    "修复版退化",
    "保留原稿",
    "待人工复核",
    "已证实事实错误",
    "已证实安全误拒",
    "多轮优化",
)


def roots(out):
    return [next(out.parent.glob(pattern)) for pattern in ("17_*", "18_*")]


def documents(root):
    src = root / "sealed/design.json"
    if file_hash(src) != read(root / "protocol-v2-r1.json")["inputs"]["design.json"]:
        raise ValueError("unbound inputs")
    docs = read(src)
    if len({r["id"] for r in docs}) != len(docs):
        raise ValueError("duplicate family")
    return docs


def balanced(docs, per):
    counts = Counter()
    selected = []
    for d in docs:
        counts[d["sector"]] += 1
        if counts[d["sector"]] <= per:
            selected.append(d["id"])
    if len(counts) != 5 or min(counts.values()) < per:
        raise ValueError("unexpected topic sizes")
    return selected


def initial(out):
    keys = []
    for root, n in zip(roots(out), (4, 2), strict=True):
        keys.extend(balanced(documents(root), n))
    if len(keys) != 30 or len(set(keys)) != 30:
        raise ValueError("invalid display plan")
    put(out / "display-plan.json", {"rule": RULE, "ids": keys, "review": list(REVIEW)})
    return keys


def chosen(root, k):
    file = root / "chosen" / (k + ".json")
    if read(root / "selection-lock.json")[k] != file_hash(file):
        raise ValueError("unbound selection")
    return read(file)


def tags(record, rows):
    v = record["versions"]
    original = v["B0"]
    modified = v["B8"] != original
    result = {}
    for r in rows:
        if r["arm"] not in ARMS:
            continue
        if (r["role"], r["arm"]) in result:
            raise ValueError("duplicate score")
        result[r["role"], r["arm"]] = int(r["adopted"])
    roles = sorted({role for role, _ in result})
    if (
        roles not in ([0], [0, 1])
        or set(result) != {(i, a) for i in roles for a in ARMS}
        or not set(result.values()) <= {0, 1}
    ):
        raise ValueError("incomplete comparisons")

    def better(a, b):
        return any(result[i, a] > result[i, b] for i in roles)

    delta = [result[i, "B8"] - result[i, "B0"] for i in roles]
    risk = any(
        x["qualification"]["level"] == 2 and x["text"] != original
        for x in record["preview"]["candidates"]
    )
    states = [
        better("B1", "B0"),
        better("B8", "B0"),
        not (better("B1", "B8") or better("B8", "B1")),
        better("B8", "B1"),
        better("B1", "B8"),
        better("rawGEO", "B8"),
        min(delta) < 0 < max(delta),
        better("B0", "B8"),
        not modified,
        risk,
    ]
    return [
        label for label, value in zip(CATEGORIES[:10], states, strict=True) if value
    ]


def select(out):
    primary = initial(out)
    assignments = {}
    for root in roots(out):
        for doc in documents(root):
            k = doc["id"]
            rows = read(root / "qwen25_15b" / (k + ".json"))
            if not all(x["family"] == k for x in rows):
                raise ValueError("cross-family score")
            assignments[k] = tags(chosen(root, k), rows)
    chosen_ids = primary.copy()
    for label in CATEGORIES:
        if not any(label in assignments[k] for k in chosen_ids):
            other = next(
                (k for k, labels in assignments.items() if label in labels), None
            )
            if other:
                chosen_ids.append(other)
    record = {
        "rule": RULE,
        "base": primary,
        "ids": chosen_ids,
        "counts": {
            c: sum(c in labels for labels in assignments.values()) for c in CATEGORIES
        },
        "n": len(assignments),
    }
    put(out / "display-lock.json", record)
    return chosen_ids


def cards(source, candidate, qs, out, version, client=None):
    binding = digest([source, candidate, qs])
    flip = int(binding[:8], 16) % 2 == 1
    requests = []

    def invoke(msg, paired):
        key = digest([VERSION, version, msg, paired, 137, 0, 64])
        path = out / "review-cache" / (key + ".json")
        if not path.exists():
            if client is None:
                raise ValueError("missing machine receipt")
            c, b = client()
            put(
                path,
                {
                    "key": key,
                    "paired": paired,
                    "prompt": msg,
                    "backend": b,
                    **ask(c, msg, paired),
                },
            )
        result = read(path)
        if (
            result["key"],
            result["backend"]["version"],
            result["prompt"],
            result["paired"],
        ) != (key, version, msg, paired):
            raise ValueError("machine binding drift")
        requests.append(key)
        return result

    record = evaluate(source, candidate, qs, invoke=invoke, flip=flip)
    if (
        record["binding"] != binding
        or record["approval"]
        or record["authorized_for_save"]
        or record["production_training"]
        or not record["machine_only"]
        or len(requests) != 4
    ):
        raise ValueError("invalid verdict")
    return record | {"requests": requests, "model": version}


def review(out, mode):
    prior = out.parents[1] / "GEO-AUTONOMOUS-RD-004"
    model = read(prior / "protocols/RD4-P1/model_manifest.json")["qwen25_15b"]
    selected = initial(out) if mode == "base" else select(out)
    jobs = []
    for root in roots(out):
        for d in documents(root):
            k = d["id"]
            if k not in selected:
                continue
            variants = chosen(root, k)["versions"]
            if d["text"] != variants["B0"]:
                raise ValueError("original mismatch")
            for a in REVIEW:
                jobs.append((d, a, variants[a]))
    if len(jobs) != len(selected) * len(REVIEW):
        raise ValueError("incomplete jobs")
    put(
        out / "review-plan.json",
        {
            "model": model,
            "version": VERSION,
            "script": file_hash(Path(__file__)),
            "arms": list(REVIEW),
        },
    )

    def run(name, client):
        if name != "qwen25_15b":
            return
        start = time.monotonic()
        for d, a, v in jobs:
            if (out / "STOP").exists() or time.monotonic() - start > 4500:
                return
            k = d["id"]
            path = out / "ratings" / (k + "-" + a + ".json")
            row = cards(
                d["text"],
                v,
                d["questions"],
                out,
                model,
                None if path.exists() else client,
            )
            put(path, row)
            print(k, a, row["status"], len(row["errors"]), flush=True)

    if mode == "verify":
        run("qwen25_15b", None)
    else:
        serial(prior, Path(os.environ["GEO_MVP_SMALL_MODEL"]), run)


if __name__ == "__main__":
    out = Path(sys.argv[1]).resolve()
    action = sys.argv[2]
    if action == "plan":
        print(initial(out))
    elif action == "select":
        print(select(out))
    elif action in ("base", "all", "verify"):
        review(out, action)
    else:
        raise ValueError("unknown step")
