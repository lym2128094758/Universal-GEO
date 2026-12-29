"""Post-freeze challenge. Preserve every original evaluation and proposal."""

import sys
from pathlib import Path

from geo.studio.bt5_language import bind
from scripts.bt4_understanding import write_csv
from scripts.bt5_evaluate import model_row, readtab
from scripts.rd2_audit225 import read


def replay(root):
    old = root.parent / "GEO-CORE-BREAKTHROUGH-004"
    out = []
    for group in ("dev", "history", "T"):
        d = next(root.glob("05_*")) / group
        cases = read(d / "review.json")
        for row, item in zip(readtab(d / "results.csv"), cases, strict=True):
            if row["arm"] != "E":
                continue
            k = row["id"]
            j = int(row["q"]) - 1
            q = item["question"]
            graph = read(next(root.glob("07_*")) / group / (k + ".json"))
            b = graph["bindings"][j]
            docs = (
                read(next(root.glob("22_*/T-input.json")))
                if group == "T"
                else read(next(old.glob("31_*/history.json")))
                + read(next(old.glob("31_*/external.json")))
            )
            s = next(z["text"] for z in docs if z["id"] == k)
            a, c = [
                model_row(d, name, k, j, s, q)[0] for name in ("qwen3_8b", "qwen25_15b")
            ]
            r = bind(s, q, a or c, second=c if a else {}, rule=b)
            new = (
                "QE3"
                if b["complete_proof"] and r["grade"] not in ("QE3", "QE4")
                else r["grade"]
            )
            out.append(
                {
                    "group": group,
                    "id": k,
                    "q": j + 1,
                    "before": row["grade"],
                    "after": new,
                    "miss": "|".join(r["missing"]),
                    "rule": int(b["complete_proof"]),
                    "old69": row["old69"],
                    "changed": new != row["grade"],
                }
            )
        print(
            group,
            sum(x["group"] == group and x["after"] in ("QE3", "QE4") for x in out),
            flush=True,
        )
    write_csv(next(root.glob("08_*")) / "binding-replay.csv", out)
    write_csv(Path("research/review/core-breakthrough005/binding-replay.csv"), out)


if __name__ == "__main__":
    replay(Path(sys.argv[1]))
