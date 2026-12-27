"""Compare mutually exclusive edits. Labels enter only after choices are fixed."""

import argparse
import random
from collections import Counter
from pathlib import Path

from geo.build_planning import plan
from geo.build_strategy import fingerprint
from geo.build_verify import verify
from scripts.rd2_audit225 import read, store
from scripts.rd2_replay279 import POLICIES, pack, proxy
from scripts.rd3_diagnose327 import proof
from scripts.rd3_measure361 import visible
from scripts.rd3_runner import file_hash


def choices(t, r):
    choices = {"O": t}
    c = next((c for c in r["options"] if c["operation"] == r["selected"]), None)
    if not c or proof(t, r["report"], c)["status"] != "SOURCE_EXACT":
        return choices
    choices["S"] = c["text"]
    unit = next(v for v in r["report"]["units"] if v["id"] == c["evidence"][0])
    a, b = unit["block_span"]
    q = r["report"]["query"]
    prefix = "\n\n问：" + q.removeprefix("根据文章，") + "\n答："
    after = prefix + t[a:b] + "\n\n"
    candidate = t[:a] + after + t[b:]
    patch = {"start": a, "end": b, "after": after, "before": t[a:b]}
    audit = verify(
        t, candidate, queries=[q], source_sha256=fingerprint(t), patches=[patch]
    )
    if (
        audit["status"] == "PASS"
        and candidate[a + len(prefix) : b + len(prefix)] == t[a:b]
        and candidate[:a] + t[a:b] + candidate[b + len(prefix) + 2 :] == t
    ):
        choices["P"] = candidate
    return choices


def search(t, q, estimates):
    src = fingerprint(t)
    problem = {
        "actions": [
            {
                "id": k,
                "gain": 100 * (value - estimates["O"]) - 1,
                "cost": 1,
                "evidence": [src],
                "queries": [fingerprint(q)],
            }
            for k, value in estimates.items()
            if k != "O"
        ],
        "steps": 1,
        "budget": 1,
        "article": src,
        "authorized": [src],
        "queries": [fingerprint(q)],
    }
    result = {}
    for pol in (*POLICIES, "EXHAUSTIVE_SEARCH"):
        r = plan(problem, pol, node_limit=256, time_ms=500)
        result[pol] = {
            "choice": "".join(r["operations"]) or "O",
            "nodes": r["nodes"],
            "gain": r["gain"],
            "status": r["status"],
            "ms": r["elapsed_ms"],
        }
    return result


def replay(root):
    out = root / "BUILD-383"
    out.mkdir(exist_ok=True)
    f = root / "BUILD-317/corpus-local.json"
    g = root / "BUILD-317/labels-local.json"
    manifest = read(root / "protocols/RD3-P3/dataset_manifest.json")
    if file_hash(f) != manifest["source"] or file_hash(g) != manifest["labels"]:
        raise ValueError("Data change")
    rng = random.Random(31337)
    records = []
    held = []
    for i, d in enumerate(read(f)):
        t = d["text"]
        q = d["queries"][0]
        r = read(root / f"BUILD-327/jobs/{i:05}.json")["result"]
        if (
            r["family"] != d["family"]
            or r["report"]["query"] != q
            or fingerprint(t) != r["report"]["version"]
        ):
            raise ValueError("Source mismatch")
        versions = choices(t, r)
        packed = {k: pack(v, q)[1] for k, v in versions.items()}
        estimates = {k: proxy(p, q) for k, p in packed.items()}
        plans = search(t, q, estimates)
        actions = [k for k in versions if k != "O"] or ["O"]
        selected = {k: v["choice"] for k, v in plans.items()}
        # The smaller overwritten range is the sentence, including when ranges coincide.
        selected.update(
            RANDOM=rng.choice(actions),
            CHEAPEST=actions[0],
            SENTENCE="S" if "S" in actions else "O",
            PARAGRAPH="P" if "P" in actions else "O",
        )
        held.append((packed, versions, d["queries"][1:2]))
        records.append(
            {
                "family": d["family"],
                "sector": d["sector"],
                "plans": plans,
                "choices": selected,
                "estimates": estimates,
                "unique": len(set(versions.values())),
                "versions": {k: fingerprint(v) for k, v in versions.items()},
            }
        )
    store(out / "predictions-local.json", records)
    refs = read(g)
    for row, (packed, versions, qs) in zip(records, held, strict=True):
        labels = refs[row["family"]]
        obs = {}
        for k, p in packed.items():
            first = labels[0]
            obs[k] = {
                "hit": int(visible(p.items(), [first["fact"]])),
                "context": int(visible(p.items(), [first["condition_context"]])),
                "other": int(
                    visible(pack(versions[k], qs[0])[1].items(), [labels[1]["fact"]])
                )
                if qs
                else None,
            }
        row["observations"] = obs
        row["choices"]["HINDSIGHT"] = max(obs, key=lambda k: obs[k]["hit"])
    summary = {}
    for policy in records[0]["choices"]:
        selected = [r["observations"][r["choices"][policy]] for r in records]
        summary[policy] = {
            "choices": dict(Counter(r["choices"][policy] for r in records)),
            **{
                m: sum(x[m] for x in selected if x[m] is not None)
                for m in ("hit", "context", "other")
            },
        }
    store(out / "replay-local.json", records)
    store(out / "aggregate.json", summary)
    print(summary)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    replay(p.parse_args().root)
