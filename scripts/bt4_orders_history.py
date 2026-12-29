"""Reproduce BT004 historical edit opportunity and veto counts (visible inputs only)."""

import json
import sys
from collections import Counter
from pathlib import Path

from geo.studio.bt4_edits import VERSION, generate
from geo.studio.bt4_proof import MODES


def history(root):
    old = root.parent / "GEO-CORE-BREAKTHROUGH-003"
    for key in ("dev48", "review152"):
        f = next(old.glob("10_*/" + key + ".json"))
        for d in json.loads(f.read_text(encoding="utf-8-sig")):
            yield {field: d[field] for field in ("id", "text", "questions", "sector")}


def main(root):
    out = next(root.glob("12_*"))
    family = []
    modes = {k: Counter() for k in MODES}
    with (out / "v2-history.jsonl").open("w", encoding="utf8") as fp:
        for article in history(root):
            rows = generate(article["text"], article["questions"])
            fp.write(json.dumps(article | {"rows": rows}, ensure_ascii=False) + "\n")
            eligible = [r for r in rows[1:] if r["eligible"]]
            family.append(
                {
                    "ordinal": len(family) + 1,
                    "proposals": len(rows) - 1,
                    "eligible": len(eligible),
                    "eligible_mechanisms": len({r["mechanism"] for r in eligible}),
                    "attempted_mechanisms": len({r["mechanism"] for r in rows[1:]}),
                    "graph_rejected": bool(rows[0]["reasons"]),
                }
            )
            for r in rows[1:]:
                m = modes[r["mechanism"]]
                m["generated"] += 1
                m["restored"] += int(r["restored"])
                m["proved_operation"] += int(r["proof"]["operation_proved"])
                m["article_pass"] += int(
                    r["proof"].get("gate") == "PASS"
                    and r["proof"].get("wp13") == "PASS"
                )
                m[r["state"]] += 1
                m["eligible"] += int(r["eligible"])
    assert len(family) == 200
    summary = {
        "version": VERSION,
        "scope": "previously visible history, no held-out claims",
        "families": len(family),
        "any_draft": sum(r["proposals"] > 0 for r in family),
        "multiple_mechanisms": sum(r["attempted_mechanisms"] >= 2 for r in family),
        "eligible_families": sum(r["eligible"] > 0 for r in family),
        "eligible_multi": sum(r["eligible_mechanisms"] >= 2 for r in family),
        "graph_rejected": sum(r["graph_rejected"] for r in family),
        "modes": modes,
    }
    (out / "v2-summary.json").write_text(json.dumps(summary, indent=2), encoding="utf8")
    (out / "v2-counts.json").write_text(json.dumps(family, indent=2), encoding="utf8")
    print(json.dumps(summary))


if __name__ == "__main__":
    main(Path(sys.argv[1]))
