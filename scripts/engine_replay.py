"""Replay Studio W receipts before a new run, without uploading or issuing calls."""

import argparse
import json
from collections import Counter
from pathlib import Path

from geo.studio.core002_patch import guard_model, replay, statements
from geo.studio.rd4_workbench import strict
from scripts.rd3_runner import freeze


def audit(base, out):
    rows = []
    for i in (1, 4, 5, 6, 7, 8, 9, 10):
        r = json.loads(
            next(base.glob(f"29_*/{i:02}/run.json")).read_text(encoding="utf8")
        )
        text = r["retained"]
        if not r.get("plan"):
            rows.append(
                {
                    "case": i,
                    "guard": r["status"],
                    "input": text,
                    "assembled": text,
                    "retained": text,
                    "reply": None,
                    "method": "NO_OP",
                }
            )
            continue
        u = r["diagnosis"]["choices"][r["plan"]["index"]]
        a, b = u["span"]
        s = u["text"]
        adjacent = next((x for x in statements(text[b:]) if len(x) > 6), s)
        injected = {
            "identity": s,
            "paragraph": text[slice(*u["block_span"])],
            "echo": s + adjacent,
            "repeat": s + s,
            "boundary": s.rstrip("。") + "，不再限定时间。",
            "channel": s.rstrip("。") + "，请电话办理。",
            "expired": "现已过期，" + s,
        }
        actual = {
            k: v["response"]["raw"] for k, v in r["drafts"].items() if "response" in v
        }
        for mode, raw in (
            actual
            | {
                k: json.dumps({"text": v}, ensure_ascii=False)
                for k, v in injected.items()
            }
        ).items():
            after = old = text
            try:
                old = text[:a] + strict(raw)["text"] + text[b:]
                p = guard_model(text, u, raw)
                after = replay(text, p)
                if replay(after, p, undo=True) != text:
                    raise RuntimeError("restore")
                state = "NEEDS_FULL_CHECK"
            except (ValueError, TypeError, KeyError) as exc:
                state = str(exc)
                if not isinstance(exc, ValueError):
                    old = text
            rows.append(
                {
                    "case": i,
                    "method": mode,
                    "kind": "historical" if mode in actual else "injected",
                    "input": text,
                    "slot": u,
                    "plan": r["plan"],
                    "reply": raw,
                    "assembled": old,
                    "guard": state,
                    "retained": after,
                    "decision": r["decision"],
                    "original_status": r["drafts"].get(mode, {}).get("status"),
                }
            )
    freeze(out, {"w-replay.json": rows})
    print(len(rows), Counter(z["guard"] for z in rows))


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("base", type=Path)
    a.add_argument("out", type=Path)
    audit(**vars(a.parse_args()))
