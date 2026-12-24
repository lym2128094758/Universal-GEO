"""Local projections from the two verified research exports, never a web collector."""

import json
import sys
from pathlib import Path

from geo.infrastructure.db.session import create_db_engine, database_url
from geo.studio.obs2 import ARCHIVE, parse_panel, persist, project_trial, summarize
from geo.studio.store import Store


def main(out):
    trial = Path("D:/Agy/game/cn-geo-framework/pilot_q015")

    def read(name):
        return [
            json.loads(v)
            for v in (trial / name).read_text("utf-8-sig").splitlines()
            if v.strip()
        ]

    panel = Path("D:/gpt/outputs/教育GEO跨Agent项目梳理/02-豆包100题回查.md")
    rows = parse_panel(panel.read_text("utf-8-sig")) + project_trial(
        read("doubao_raw_runs.jsonl"),
        read("work/given.jsonl"),
        read("questions.jsonl"),
        read("pages.jsonl"),
    )
    if any(
        x.get("answer") or x["training"] or x["causal"] or x["publication"]
        for x in rows
    ):
        raise ValueError("用途不符合本机元数据导入")
    db = Store(create_db_engine(database_url()))
    result = persist(db, ARCHIVE, rows)
    evidence = {
        "write": result,
        "verified": len(db.read(ARCHIVE, "obs2")),
        "groups": summarize(rows),
    }
    out.mkdir(parents=True, exist_ok=True)
    (out / "metadata.json").write_text(
        json.dumps(evidence, ensure_ascii=False, indent=2), encoding="utf8"
    )
    print(result, evidence["verified"])


if __name__ == "__main__":
    main(Path(sys.argv[1]) / "11_历史观测导入")
