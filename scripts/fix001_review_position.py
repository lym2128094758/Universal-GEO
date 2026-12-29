"""Hold both texts fixed, swap only the anonymous key labels; no tuning or reranking."""

import json
import os
import sys
from collections import Counter
from pathlib import Path

from geo.studio.fix001_review import DIMS, VERSION, ask, ballot, digest, parse
from scripts.bt_history import write
from scripts.fix001_review import deck
from scripts.fix001_review_audit import load_panel
from scripts.rd4_models441 import serial
from scripts.v4_machine_review import put, read


def invert(prompt):
    prefix, body = prompt.split("\n", 1)
    fields = json.loads(body)
    left = fields.pop("甲")
    right = fields.pop("乙")
    return (
        prefix
        + "\n"
        + json.dumps(fields | {"乙": left, "甲": right}, ensure_ascii=False)
    )


def run(base, out, public):
    _, _, old = load_panel(base)
    main = deck(base)
    sample = [main[j["i"]] for j in old[109:]]
    prev = base / "GEO-AUTONOMOUS-RD-004"
    model = read(prev / "protocols/RD4-P1/model_manifest.json")["qwen25_15b"]
    frozen = read(out / "ratings-lock.json")
    assert len(frozen) == 199 and len(sample) == 12
    rows = []
    spent = []

    def study(name, client):
        if name != "qwen25_15b":
            return
        for key, t, v, q, _, _, _, flip in sample:
            r = read(out / "records" / (key + ".json"))
            assert digest(r) == frozen[key]
            prompts, _ = ballot(t, v, q, flip)
            for phase in ["primary", "reverse"]:
                prompt = invert(prompts[phase])
                uid = digest([VERSION, model, prompt, True, 137, 0, 64])
                p = out / "positions" / (uid + ".json")
                if not p.exists():
                    if (out / "STOP").exists():
                        raise InterruptedError("local stop")
                    c, b = client()
                    put(p, dict(prompt=prompt, backend=b, **ask(c, prompt, True)))
                a = read(p)
                assert a["prompt"] == prompt and a["backend"]["version"] == model
                spent.append(a)
                parsed = parse(a["raw"], True) if a["finish"] == "stop" else None
                for dim in DIMS:
                    before = r["scores"][phase][dim]
                    after = parsed[dim] if parsed else "invalid"
                    known = before in ("甲", "乙") and after in ("甲", "乙")
                    rows.append(
                        {
                            "id": key,
                            "phase": phase,
                            "dimension": dim,
                            "before": before,
                            "after": after,
                            "both_directional": int(known),
                            "same_label": int(known and before == after),
                            "same_position": int(known and before != after),
                        }
                    )

    serial(prev, Path(os.environ["GEO_MVP_SMALL_MODEL"]), study)
    assert len(spent) == 24 and len({r["prompt"] for r in spent}) == 24
    write(public / "fix05-position.csv", rows)
    result = {
        k: dict(Counter(r["after"] for r in rows if r["dimension"] == k))
        | {
            tag: sum(r[tag] for r in rows if r["dimension"] == k)
            for tag in ["both_directional", "same_label", "same_position"]
        }
        for k in DIMS
    }
    result.update(
        requests=len(spent),
        valid=sum(not a["error"] for a in spent),
        input_tokens=sum(a["usage"]["prompt_tokens"] for a in spent),
        output_tokens=sum(a["usage"]["completion_tokens"] for a in spent),
        seconds=round(sum(a["elapsed"] for a in spent), 3),
    )
    put(public / "fix05-position.json", result)
    print(result)


if __name__ == "__main__":
    run(*map(Path, sys.argv[1:]))
