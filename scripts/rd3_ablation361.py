"""Post-hoc tests for query echo, answer extraction and missing context."""

import argparse
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.build_verify import verify
from scripts.rd2_audit225 import read, store
from scripts.rd2_replay279 import coverage, pack
from scripts.rd3_measure361 import visible
from scripts.rd3_runner import freeze


def measure(t, q, label):
    chunks, packed, used = pack(t, q)
    s = label["fact"]
    paragraph = label["condition_context"]
    return {
        "hit": int(visible(packed.items(), [s])),
        "context": int(visible(packed.items(), [paragraph])),
        "union": coverage(chunks, packed, paragraph),
        "used": used,
    }


def run(d):
    out = d / "BUILD-361/ablation"
    freeze(
        out,
        {
            "protocol.json": {
                "phase": "posthoc",
                "controls": [
                    "unchanged",
                    "qa",
                    "sentence_only",
                    "neutral_label",
                    "context",
                    "alternate_query",
                    "second_probe",
                ],
                "budget": 256,
                "primary_unchanged": True,
                "selection": "all assigned; replace only source-exact QA; no edits saved",
            }
        },
    )
    docs = read(d / "BUILD-317/corpus-local.json")
    refs = read(d / "BUILD-317/labels-local.json")
    results = []
    for i, doc in enumerate(docs):
        r = read(d / f"BUILD-327/jobs/{i:05}.json")["result"]
        labels = refs[doc["family"]]
        t = doc["text"]
        q = doc["queries"][0]
        opt = next(
            (
                x
                for x in r["options"]
                if x["operation"] == r["selected"]
                and x["independent"]["status"] == "SOURCE_EXACT"
            ),
            None,
        )
        variants = dict.fromkeys(
            ("original", "qa", "sentence_only", "neutral_label", "context"), t
        )
        review = None
        if opt:
            p = opt["patch"]
            a, b = p["start"], p["end"]
            variants["qa"] = opt["text"]
            for k, prefix in (("sentence_only", ""), ("neutral_label", "资料摘录：")):
                variants[k] = t[:a] + "\n\n" + prefix + t[a:b] + "\n\n" + t[b:]
            u = next(u for u in r["report"]["units"] if u["id"] == opt["evidence"][0])
            x, y = u["block_span"]
            after = p["after"].split("\n答：")[0] + "\n答：" + t[x:y] + "\n\n"
            check = {"start": x, "end": y, "before": t[x:y], "after": after}
            variants["context"] = t[:x] + after + t[y:]
            audit = verify(
                t,
                variants["context"],
                source_sha256=fingerprint(t),
                queries=[q],
                patches=[check],
            )
            review = audit["status"]
        observations = {k: measure(v, q, labels[0]) for k, v in variants.items()}
        alt = (
            q.split("关于")[0].replace("根据文章，", "").replace("一节", "部分")
            + "有何说明？"
        )
        for k in ("original", "qa", "context"):
            observations[k + "_no_hint"] = measure(variants[k], alt, labels[0])
            if len(labels) > 1:
                observations[k + "_other"] = measure(
                    variants[k], labels[1]["query"], labels[1]
                )
        results.append(
            {
                "family": doc["family"],
                "observation": observations,
                "context_check": review,
            }
        )
    keys = sorted({k for r in results for k in r["observation"]})
    summary = {}
    for k in keys:
        cells = [r["observation"][k] for r in results if k in r["observation"]]
        summary[k] = {
            "n": len(cells),
            "hit": sum(x["hit"] for x in cells),
            "context": sum(x["context"] for x in cells),
            "union": sum(x["union"] for x in cells if x["union"] is not None),
            "union_n": sum(x["union"] is not None for x in cells),
        }
    summary["context_gate"] = dict(
        Counter(r["context_check"] or "NO_EDIT" for r in results)
    )
    store(out / "observations-local.json", results)
    store(out / "aggregate.json", summary)
    print(summary)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    run(p.parse_args().root)
