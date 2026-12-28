"""Two real preview edits per pair, including negative controls. Never execute a denied path."""

import sys
from pathlib import Path

from geo.studio.core002_patch import check
from geo.studio.engine_v3_lab import locations, measure
from geo.studio.engine_v4 import optimize
from scripts.engine_v2_width import write
from scripts.rd2_audit225 import store


def replay(out):
    t = "中心设有阅览室。甲设备在节能模式下功率为100瓦。乙设备在普通模式下功率为200瓦。甲设备又称甲型仪器。根据《操作规程》，甲设备仅适用于成人。"
    qs = [
        "甲设备在节能模式下功率是多少瓦？",
        "乙设备在普通模式下功率是多少瓦？",
        "甲设备又称什么？",
        "甲设备仅适用于谁？",
    ]
    first = optimize(t, qs)
    anchors = [a["evidence"] for a in first["diagnosis"]]
    trials = []
    logs = []
    for a, b in [
        ("entity", "E06"),
        ("parameter", "table"),
        ("evidence", "bullet"),
        ("conditional_qa", "lead"),
        ("section", "index"),
        ("multi", "lead"),
    ]:
        u = next(x for x in first["candidates"] if x["id"] == a)
        second = optimize(u["text"], qs)
        v = next((x for x in second["candidates"] if x["id"] == b), None)
        final = check(t, v["text"], qs)[0] if v else "NO_SLOT"
        admitted = bool(u["eligible"] and v and v["eligible"] and final == "PASS")
        trials.append(
            {
                "first": a,
                "second": b,
                "first_gate": u["gate"],
                "second_gate": v["gate"] if v else "NO_SLOT",
                "whole": final,
                "eligible": admitted,
                "release": False,
            }
        )
        logs.append(
            {
                "first": u,
                "second": v,
                "locations": len(locations(u["text"], qs)),
                "measured": measure(v["text"], qs, anchors) if v else None,
            }
        )
    store(out / "interaction-local.json", logs)
    write(out / "interactions.csv", trials)


if __name__ == "__main__":
    replay(Path(sys.argv[1]))
