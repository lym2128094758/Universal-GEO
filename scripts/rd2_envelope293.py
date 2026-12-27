"""Secondary parsing intervention on archived responses. No effect on strict results."""

import argparse
import re
from collections import Counter
from pathlib import Path

from scripts.rd2_model251 import OfflineNLI, decode, evaluate, fingerprint, read, store


def unframe(raw):
    match = re.fullmatch(r"```json\r?\n([^`]+)\r?\n```", raw)
    if match and isinstance(decode(match[1]), str):
        return match[1]
    return raw


def main(root, model):
    out = root / "BUILD-293"
    tasks = read(root / "BUILD-251/assignment-private-local.json")
    docs = {
        r["family"]: r["research_text"]
        for r in read(
            root.parent
            / "GEO-AUTONOMOUS-RD-001/BUILD-187/natural-corpus-private-local.json"
        )
    }
    nli = OfflineNLI(model, batch_size=1)
    results = []
    jobs = read(out / "ledger.json")["jobs"]
    for i, task in enumerate(tasks):
        doc = docs[task["family"]]
        receipt = jobs[f"{i:05}"]["result"]
        raw = receipt["raw"]
        if receipt["arm"] != task["arm"] or fingerprint(doc) != task["source"]:
            raise ValueError("Changed input")
        result = evaluate(task, doc, unframe(raw), nli)
        results.append(
            result | {"arm": task["arm"], "wrapper_removed": unframe(raw) != raw}
        )
    store(out / "secondary-private-local.json", results)
    summary = {
        arm: dict(Counter(r["status"] for r in results if r["arm"] == arm))
        for arm in ("A1", "A2", "A4")
    }
    store(out / "secondary.json", summary)
    print(summary)


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("nli", type=Path)
    args = p.parse_args()
    main(args.root, args.nli)
