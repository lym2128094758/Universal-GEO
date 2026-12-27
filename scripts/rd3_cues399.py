"""Development replay of ambiguity triage. Never authorizes a write."""

import argparse
import re
from collections import Counter
from pathlib import Path

from geo.studio.rd3_order import supplement
from scripts.rd2_audit225 import read, store
from scripts.rd3_diagnose327 import proof
from scripts.rd3_runner import file_hash


def classify(t, r):
    c = next((x for x in r["options"] if x["operation"] == r["selected"]), None)
    report = r["report"]
    if not c or proof(t, report, c)["status"] != "SOURCE_EXACT":
        return "NO_PROOF"
    hints = re.findall("「([^」]+)」", report["query"])
    if len(hints) != 1:
        return "UNRESOLVED"
    matching = [u["id"] for u in report["units"] if hints[0] in u["text"]]
    if matching != c["evidence"]:
        return "AMBIGUOUS"
    if supplement(t, c)["status"] != "PASS":
        return "ORDER"
    return "SHADOW"


def run(root):
    out = root / "BUILD-399"
    out.mkdir(exist_ok=True)
    dataset = read(root / "protocols/RD3-P5/dataset_manifest.json")
    corpus = root / "BUILD-317/corpus-local.json"
    labels = root / "BUILD-317/labels-local.json"
    if file_hash(corpus) != dataset["source"] or file_hash(labels) != dataset["labels"]:
        raise ValueError("Detached corpus")
    docs = read(corpus)
    jobs = [
        read(root / f"BUILD-327/jobs/{i:05}.json")["result"] for i in range(len(docs))
    ]
    decisions = []
    for d, j in zip(docs, jobs, strict=True):
        if d["family"] != j["family"] or j["report"]["query"] != d["queries"][0]:
            raise ValueError("Crossed diagnosis")
        decisions.append({"family": d["family"], "route": classify(d["text"], j)})
    store(out / "cue-local.json", decisions)
    refs = read(labels)
    test = read(root / "BUILD-361/ablation/observations-local.json")
    counts = Counter()
    for decision, j, r in zip(decisions, jobs, test, strict=True):
        if decision["family"] != r["family"]:
            raise ValueError("Crossed score")
        status = decision["route"]
        c = next((x for x in j["options"] if x["operation"] == j["selected"]), None)
        if status != "NO_PROOF":
            aligned = c["patch"]["before"] == refs[r["family"]][0]["fact"]
            counts[status + ("/MATCH" if aligned else "/OTHER")] += 1
        else:
            counts[status] += 1
        for k in ("qa", "context"):
            choice = k if status == "SHADOW" else "original"
            for field in ("hit", "context"):
                counts[k + "/" + field] += r["observation"][choice][field]
            if choice + "_other" in r["observation"]:
                counts[k + "/other"] += r["observation"][choice + "_other"]["hit"]
    store(out / "ambiguity.json", dict(counts))
    print(dict(counts))


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    run(p.parse_args().root)
