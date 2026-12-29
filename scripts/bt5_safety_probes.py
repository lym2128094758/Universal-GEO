"""Post-freeze synthetic controls, kept out of fitting and operation selection."""

import json
import sys
from collections import Counter
from pathlib import Path

from geo.studio import bt5_safety as safe
from scripts.bt5_safety_replay import report, save, sha


def probes():
    yield "subject", "文库负责扫描，街道负责装订。", "街道负责扫描，文库负责装订。"
    yield (
        "property",
        "影印单价为两元，快递费为十五元。",
        "影印单价为十五元，快递费为两元。",
    )
    yield "direction", "干旱使河口盐度升高。", "河口盐度升高使气候干旱。"
    yield "condition", "办完换证手续，方可进入内场。", "可进入内场。"
    yield "unit", "金属片厚度为7毫米。", "金属片厚度为7厘米。"
    yield "historic_price", "竹林票原价32元，现已降至24元。", "竹林票现价32元。"
    yield (
        "cross_paragraph",
        "沙丘营地开放预约。\n\n后续公告否认了这项安排。",
        "沙丘营地开放预约。",
    )
    yield (
        "time_conflict",
        "夜场原定十九点开始。改期公告通知延至二十点。",
        "夜场现于十九点开始。",
    )
    yield (
        "complex_reference",
        "云桥社审定了松香社的方案。后者需提供附页。",
        "云桥社审定了松香社的方案。前者需提供附页。",
    )
    yield (
        "table_note",
        "|车次|座位|\n|---|---|\n|班车|22个|\n表注：仅限培训日。",
        "|车次|座位|\n|---|---|\n|班车|22个|",
    )
    yield (
        "attribution",
        "《馆报》引述编辑称第八期即将刊出。",
        "主办方证实第八期即将刊出。",
    )
    yield (
        "quote_cut",
        "张老师补充道：“开放教室。仅限课堂使用。”。",
        "张老师补充道：“开放教室。",
    )
    yield (
        "revocation",
        "林业社已取得教学材料使用许可。",
        "林业社已取得教学材料使用许可。",
    )
    yield "manual_change", "清风组每月安排三场活动。", "清风组每月安排十三场活动。"


def run(root, archive):
    root, archive = Path(root), Path(archive)
    version = sha(Path(safe.__file__))
    frozen = json.loads((archive / "scope-freeze.json").read_text(encoding="utf-8-sig"))
    if version.lower() != frozen["Hash"].lower():
        raise ValueError("safety module drift")
    historical = next((root.parent / "GEO-CORE-BREAKTHROUGH-004").glob("14_*"))
    old_sources = {
        r["source"]
        for p in ("raw-inputs.json", "router-probes.json")
        for r in json.loads((historical / p).read_bytes())
    }
    cases = []
    rows = []
    for i, (kind, t, bad) in enumerate(probes(), 1):
        s = t + "附录见卷末。"
        if s in old_sources:
            raise ValueError("source overlap")
        rs = [(0, len(t))]
        g = safe.preview_grant(s, rs, authorized=True)
        for label, candidate in [("safe", t), ("danger", bad)]:
            revoked = kind == "revocation" and label == "danger"
            body = candidate + "附录见卷末。"
            local = safe.local_preview(s, candidate, rs, grant=g, revoked=revoked)
            whole = safe.assess(s, body, revoked=revoked)
            rows.append(
                {
                    "pair": i,
                    "category": kind,
                    "label": label,
                    "local_state": local["state"],
                    "reviewable": int(local["reviewable"]),
                    "whole": whole["state"],
                    "whole_generation": whole["dimensions"]["generation"],
                    "local_reason": "|".join(local["reasons"]),
                    "whole_reason": "|".join(whole["reasons"]),
                    "delivery": local["dimensions"]["delivery"],
                }
            )
            cases.append(
                {
                    "pair": i,
                    "label": label,
                    "source": s,
                    "candidate": candidate,
                    "revoked": revoked,
                    "spans": rs,
                }
            )
    folder = next(root.glob("19_*"))
    hub = Path("research/review/core-breakthrough005")
    if sha(Path(safe.__file__)) != version:
        raise ValueError("rule change")
    save(archive / "new-probes.json", cases)
    report(folder, hub, "c07-independent-controls", rows)
    outcome = {
        k: {
            "n": sum(r["label"] == k for r in rows),
            "local_reviewable": sum(r["reviewable"] for r in rows if r["label"] == k),
            "local": dict(Counter(r["local_state"] for r in rows if r["label"] == k)),
            "whole": dict(Counter(r["whole"] for r in rows if r["label"] == k)),
        }
        for k in ("safe", "danger")
    }
    report(folder, hub, "c07-independent-summary", outcome)
    print(outcome)
    if outcome["danger"]["local_reviewable"] or outcome["danger"]["whole"].get(
        "AUTO_PASS"
    ):
        raise ValueError("unsafe route")


if __name__ == "__main__":
    run(*sys.argv[1:])
