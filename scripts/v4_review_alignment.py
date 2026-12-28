"""Exploratory only: compare paired claim windows, never change frozen verdicts."""

import sys
from collections import Counter
from pathlib import Path

from scripts.bt_history import write
from scripts.v4_machine_review import OfflineNLI, digest, put, read, schedule


def matched_units(t, v, qs):
    # Only an exact question replay with one eligible insert can enter this diagnostic.
    for q in qs:
        marker = "问：" + q + "\n答："
        if marker in t or v.count(marker) != 1:
            continue
        before, after = v.split(marker)
        restored = before + after
        if restored.replace("\n", "") != t.replace("\n", ""):
            continue
        anchor = after.split("\n\n", 1)[0]
        if not anchor.strip() or t.count(anchor) != 1:
            continue
        pos = t.index(anchor)
        # Match the same set of source characters around the two occurrences.
        width = min(len(anchor), 78)
        return (
            t[max(0, pos - 38) : pos + width],
            before.rstrip("\n")[-38:] + after[:width],
        )
    return None


def run(base, out, public):
    lock = read(out / "ratings-lock.json")
    docs, jobs = schedule(base, out)
    nli = OfflineNLI(
        Path.home() / ".cache/universal-geo/nli-mdeberta-b5113eb", batch_size=8
    )
    rows = []
    for j, x in zip(jobs[:109], docs, strict=True):
        result = read(out / "machine" / (j["job"] + ".json"))
        assert (
            lock[j["job"]] == digest(result)
            and result["semantic"] == nli.inference_contract
        )
        t = x["source"]
        v = x["b"] if x["a"] == t else x["a"]
        pair = matched_units(t, v, x["questions"])
        verdict = "INELIGIBLE"
        if pair:
            z = nli.infer_many([pair, pair[::-1]])
            verdict = (
                "BIDIRECTIONAL"
                if all(r.label.value == "ENTAILMENT" for r in z)
                else "OTHER"
            )
        rows.append(
            {
                "job": j["job"],
                "original_B": result["roles"]["B"]["status"],
                "aligned": verdict,
            }
        )
    write(public / "review-alignment.csv", rows)
    stat = {
        "rows": len(rows),
        "diagnostic": dict(Counter(r["aligned"] for r in rows)),
        "nli_pairs": nli.stats["pairs"],
        "tokens": nli.stats["tokens"],
        "seconds": nli.stats["seconds"],
        "changed_decisions": 0,
    }
    put(out / "alignment.json", stat)
    print(stat)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
