"""Local BUILD-004 evidence. No article text or identities are exported."""

import argparse
import json
from collections import Counter
from pathlib import Path
from random import Random

from sqlalchemy import text

from geo.infrastructure.db.session import create_db_engine, database_url
from geo.studio.flow import digest
from geo.studio.sdk4 import (
    CARDS,
    CATALOG,
    OPS,
    VERSION,
    calibrate,
    inspect_candidate,
    replay,
)

SEED = 20261225
RULE = {"field": "ctx.char_count", "op": "GE", "value": 10}


def evaluate_catalog():
    rows = []
    for sid, card in CARDS.items():
        req = {"title": "路由编译检查", "parent": sid, "rule": RULE}
        report = inspect_candidate(req)
        assert sorted(report["order"]) == sorted(card["operation_ids"])
        rows.append(
            {
                "strategy_id": sid,
                "compiled": report["order"],
                "ready_without_other_strategies": report["eligible"],
                "issues": report["conflicts"],
                "requirements": report["requirements"],
            }
        )
    assert sorted(k for r in rows for k in r["compiled"]) == sorted(OPS)
    return rows


def historical():
    """Only synthetic workbench acceptance spaces, only bound historical versions."""
    url = database_url()
    if (
        url.host not in {"127.0.0.1", "localhost", "::1"}
        or url.database != "geo_offline"
    ):
        raise ValueError("仅可连接本机离线研究库")
    engine = create_db_engine(url)
    counters = Counter()
    try:
        with engine.connect() as db:
            db.execute(text("SET TRANSACTION READ ONLY"))
            rows = db.execute(
                text("""
                SELECT d.space, d.body AS candidate, a.body AS doc
                FROM geo_studio.records d
                LEFT JOIN geo_studio.records a ON a.space=d.space AND a.kind='article'
                 AND a.name=d.body->>'article'
                 AND CAST(a.revision AS text)=d.body->>'revision'
                WHERE d.kind='dsl2' AND d.space LIKE '联合验收-%'
                ORDER BY d.created
            """)
            ).mappings()
            for row in rows:
                counters["records"] += 1
                req, doc = row["candidate"], row["doc"]
                if not doc or req["source"] != digest(doc["text"]):
                    counters["unmatched"] += 1
                    continue
                if req.get("status") != "QUARANTINE" or req.get("enabled") is not False:
                    counters["not_quarantined"] += 1
                    continue
                trial = inspect_candidate(req, doc, req["query"], tenant=row["space"])
                same = (
                    trial["simulation"]["result"] == req["result"]
                    and trial["simulation"]["trace"] == req["trace"]
                )
                counters["original_dsl_match" if same else "original_dsl_mismatch"] += 1
                if replay(req, doc, req["query"], trial, tenant=row["space"])["match"]:
                    counters["new_trace_recomputed"] += 1
    finally:
        engine.dispose()
    return dict(counters)


def evaluate_thresholds():
    rng = Random(SEED)
    samples = []
    for i in range(480):
        field = rng.random()
        industry = rng.choice(["教育", "制造"])
        platform = rng.choice(["本地甲", "本地乙"])
        length = rng.choice([400, 1500, 5000, 12000])
        boundary = (
            0.35
            + 0.2 * (industry == "制造")
            + 0.1 * (platform == "本地乙")
            + 0.05 * (length > 5000)
        )
        samples.append(
            {
                "id": f"sample-{i}",
                "split": "train" if i < 360 else "test",
                "authorized": True,
                "industry": industry,
                "platform": platform,
                "length": length,
                "value": field,
                "success": field + rng.gauss(0, 0.1) >= boundary,
            }
        )
    return {
        "source": "SYNTHETIC",
        "seed": SEED,
        "sample_digest": digest(samples),
        **calibrate(
            samples, fixed=0.5, industry="教育", platform="本地甲", length=1500
        ),
    }


def demo():
    req = {
        "title": "问候移位研究",
        "parent": "STR_CORE_0001",
        "rule": RULE,
        "operations": ["OP_01B", "OP_02A"],
        "requires": ["STR_CORE_0002"],
    }
    traces = {}
    for key, tail in (
        ("numeric", "开放时间为10天。"),
        ("conditional", "仅限本人办理。"),
    ):
        doc = {
            "format": "markdown",
            "frozen": [],
            "text": "# 图书馆\n\n大家好！\n\n"
            + "介绍内容供参考。" * 24
            + "\n\n## 说明\n\n"
            + tail,
        }
        trial = inspect_candidate(req, doc, tenant="demo")
        assert trial["simulation"]["changed"] == (key == "numeric")
        assert replay(req, doc, "", trial, tenant="demo")["match"]
        traces[key] = trial
    return traces


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("--local-history", action="store_true")
    args = parser.parse_args()
    catalog = evaluate_catalog()
    result = {
        "sdk": VERSION,
        "executor": CATALOG["version"],
        "scope": "RESEARCH_ONLY",
        "catalog": catalog,
        "synthetic_demo": demo(),
        "calibration": evaluate_thresholds(),
        "historical_dsl": historical() if args.local_history else "NOT_RUN",
    }
    result["counts"] = {
        "strategies": len(catalog),
        "operations": len(OPS),
        "standalone": sum(r["ready_without_other_strategies"] for r in catalog),
    }
    args.directory.mkdir(parents=True, exist_ok=True)
    path = args.directory / "sdk4.json"
    content = json.dumps(result, ensure_ascii=False, allow_nan=False, indent=2) + "\n"
    if path.exists() and path.read_text(encoding="utf8") != content:
        raise FileExistsError("请改用新的运行目录，以保留之前的验收证据")
    path.write_text(content, encoding="utf8")
    print(result["counts"], result["historical_dsl"])


if __name__ == "__main__":
    main()
