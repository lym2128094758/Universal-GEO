"""Rebuild the prior blind deck, all prompts and both unblindings from local receipts."""

import json
import sys
from collections import Counter
from pathlib import Path

from geo.studio.engine_v4_review import VERSION, changes, digest, prompts, qjudge
from scripts.bt_history import read, table
from scripts.v4_machine_review import put


def load_panel(base):
    path = next(base.glob("GEO-BREAKTHROUGH-001/13_*/review.html"))
    panel = json.JSONDecoder().raw_decode(
        path.read_text(encoding="utf8").split("const data=", 1)[1]
    )[0]
    old = next(base.glob("GEO-ENGINE-V4/04_*"))
    schedule = read(old / "schedule-local.json")
    if len(panel) != 109 or digest(panel) != schedule["panel"]:
        raise ValueError("Panel changed")
    return old, panel, schedule["jobs"]


def article(row):
    s = row["source"]
    if (row["a"] == s) + (row["b"] == s) != 1:
        raise ValueError("ambiguous blind pair")
    return s, row["a"] if row["b"] == s else row["b"], row["questions"]


def audit(base):
    old, panel, jobs = load_panel(base)
    expected = table(Path("research/review/engine-v4/review-votes.csv"))
    locks = read(old / "ratings-lock.json")
    controls = read(old / "controls-local.json")
    pins = read(base / "GEO-AUTONOMOUS-RD-004/protocols/RD4-P1/model_manifest.json")
    result = Counter()
    votes = []
    for ix, j in enumerate(jobs + controls):
        control = ix >= len(jobs)
        s, c, qs = (
            (j["source"], j["candidate"], []) if control else article(panel[j["i"]])
        )
        flip = j["flip"]
        r = (
            read(old / "controls" / (str(j["row"]) + ".json"))
            if control
            else read(old / "machine" / (j["job"] + ".json"))
        )
        if not control:
            assert j == r["job"] and digest(r) == locks[j["job"]]
            assert bool(int(expected[ix]["left_candidate"])) == flip
        assert r["binding"] == digest([s, c, qs])
        deck = prompts(s, c, qs, flip)
        row = {}
        for role, key in zip("AC", r["requests"], strict=True):
            receipt = read(
                old / ("control-cache" if control else "cache") / (key + ".json")
            )
            prompt, short = deck[role]
            assert receipt["role"] == role and receipt["prompt"] == prompt
            assert receipt["backend"]["version"] == pins["qwen25_15b"]
            assert (
                key
                == digest([VERSION, pins["qwen25_15b"], role, prompt, 137, 0, 80])
                == receipt["key"]
            )
            parsed = json.loads(receipt["raw"])
            assert parsed == receipt["answer"]
            vote = qjudge(
                role, lambda *_, data=parsed: data, prompt, short, flip, changes(s, c)
            )
            assert all(
                vote[k] == r["roles"][role][k]
                for k in ("status", "pick", "reason", "excerpt")
            )
            result["parsed"] += 1
            result["max_prompt_tokens"] = max(
                receipt["usage"]["prompt_tokens"], result["max_prompt_tokens"]
            )
            if control:
                continue
            choice = {"左": "left", "右": "right", "不明": "unknown", "相当": "tie"}[
                parsed["pick"]
            ]
            side = "left" if flip else "right"
            identity = (
                ("edit" if choice == side else "source")
                if choice in ("left", "right")
                else choice
            )
            assert (
                expected[ix][role + "_pick"] == choice
                and expected[ix][role + "_vote"] == identity
            )
            row[role] = identity
            result["identity_checked"] += 1
            if not j["reverse"]:
                result[role + "_excerpt"] += int(short)
                result[role + "_right"] += choice == "right"
                result[role + "_last_option"] += choice == "unknown"
                if len(s) != len(c) and choice in ("left", "right"):
                    result[role + "_length_n"] += 1
                    result[role + "_longer"] += (identity == "edit") == (
                        len(c) > len(s)
                    )
                result[role + "_right_" + ("excerpt" if short else "full")] += (
                    choice == "right"
                )
            else:
                assert flip != jobs[j["i"]]["flip"]
                result[role + "_stable"] += identity == votes[j["i"]][role]
        votes.append(row)
    assert result["parsed"] == 362 and result["identity_checked"] == 242
    return dict(result)


if __name__ == "__main__":
    result = audit(Path(sys.argv[1]))
    put(Path(sys.argv[2]) / "preflight.json", result)
    print(result)
