"""Independent S1 replay on historical V3, disjoint from S1 planning and verification panels."""

import sys
from collections import Counter
from pathlib import Path

from geo.build_lab.mvp_engine import prompt
from geo.build_strategy import fingerprint
from geo.studio.engine_v4_plan import expanded
from scripts.bt_infer import local, peers, search
from scripts.engine_v2_width import write
from scripts.engine_v3_stats import paired
from scripts.rd2_audit225 import read
from scripts.rd3_runner import file_hash, freeze
from scripts.rd4_score471 import score


def replay(base, p, mode):
    root = next(base.glob("GEO-ENGINE-V3/18_*"))
    protocol = read(root / "V3-protocol.json")
    assert all(
        file_hash(root / "sealed" / k) == h for k, h in protocol["inputs"].items()
    )
    docs = read(root / "sealed/design.json")
    counts = Counter()
    panel = []
    for d in docs:
        counts[d["sector"]] += 1
        if 8 <= counts[d["sector"]] <= 17:
            panel.append(d)
    assert len(panel) == 60
    definition = {
        "assignment": [d["id"] for d in panel],
        "protocol": file_hash(root / "V3-protocol.json"),
        "selector": file_hash(Path("src/geo/studio/engine_v4_plan.py")),
        "runner": file_hash(Path(__file__)),
        "endpoint": "Exploratory S1 vs original, strict first hidden adoption. Prior V3 families 8 through 17 by topic. No pooling or threshold changes. Frozen raw responses reused by exact prompt.",
    }
    if mode == "prepare":
        freeze(p, {"study.json": definition})
        pins = {}
        for d in panel:
            k = d["id"]
            z = expanded(d["text"], d["questions"])
            row = next(r for r in z["candidates"] if r["id"] == z["selected_id"])
            freeze(p / "choices", {k + ".json": row})
            pins[k] = file_hash(p / "choices" / (k + ".json"))
        freeze(p, {"choices.json": pins})
        return
    assert read(p / "study.json") == definition
    pins = read(p / "choices.json")
    assert len(pins) == 60 and all(
        file_hash(p / "choices" / (k + ".json")) == h for k, h in pins.items()
    )
    refs = read(root / "sealed/hidden-local.json")
    version = read(base / "GEO-AUTONOMOUS-RD-004/protocols/RD4-P1/model_manifest.json")[
        "qwen25_15b"
    ]

    def run(ask):
        rows = []
        for d in panel:
            if (p / "STOP").exists():
                return
            k = d["id"]
            old = read(root / "answers3" / (k + ".json"))
            item = read(p / "choices" / (k + ".json"))
            for j, ref in enumerate(refs[k]["hidden"][:2]):
                orig = next(r for r in old if r["arm"] == "A0" and r["role"] == j)
                raw = read(root / "cache" / (orig["request"] + ".json"))
                a, b = [
                    search(t, peers(d, docs), ref) for t in (d["text"], item["text"])
                ]
                assert (
                    fingerprint(prompt(ref["query"], a)) == raw["prompt_hash"]
                    and raw["model_version"] == version
                )
                before = score(raw["raw"], raw["finish"], a, ref)
                reused = a["parts"] == b["parts"]
                result = (
                    score(raw["raw"], raw["finish"], b, ref)
                    if reused
                    else ask(k, b, ref)
                )
                rows.append(
                    {
                        "family": k,
                        "role": j,
                        "operation": item["operation"],
                        "reused": int(reused),
                        "original": int(before["adopted"]),
                        "new": int(result["adopted"]),
                        "old_answer": int(before["correct"]),
                        "new_answer": int(result["correct"]),
                        "both_parsed": int(before["parsed"] and result["parsed"]),
                    }
                )
        write(p / "seam-replay.csv", rows)
        write(
            p / "seam-impact.csv",
            [
                dict(
                    role=j,
                    **paired(
                        [r["new"] - r["original"] for r in rows if r["role"] == j]
                    ),
                )
                for j in range(2)
            ],
        )

    local(base, p, run)


if __name__ == "__main__":
    replay(Path(sys.argv[1]), Path(sys.argv[2]), sys.argv[3])
