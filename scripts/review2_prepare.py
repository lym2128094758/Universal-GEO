"""Rebuild review tasks from sealed inputs. Store text only in the local isolated database."""

import argparse
import json
from collections import Counter
from pathlib import Path

from sqlalchemy import text

from geo.build_audit import DEFAULT, candidates, cell, digest, read, rows, sources
from geo.build_audit.__main__ import checked_drafts, save
from geo.build_audit.ledger import manifest, reconcile
from geo.build_planning.historical import replay
from geo.build_planning.reward import DIMENSIONS
from geo.infrastructure.db.session import create_db_engine, database_url
from geo.studio.review2 import ARCHIVE, POOLS, local_reward, pareto
from geo.studio.store import Store, encoded
from scripts.geo_model002_r2_corpus import checked

HIST, EVID, SYN = POOLS
BASE = DEFAULT.parent / "GEO-SYSTEM-BUILD-001"


def require(condition, why):
    if not condition:
        raise ValueError(why)


def quote(source, value, authorized):
    start = source.find(value)
    if start < 0:
        require(value in authorized, "unanchored evidence")
        return {"quote": value, "start": None, "end": None, "version": "supplement-v1"}
    return {
        "quote": value,
        "start": start,
        "end": start + len(value),
        "version": "source-v1",
    }


def diagnostic(source, raw, question, receipt):
    result = local_reward(source, raw, [question])

    def subset(skip):
        original = source.encode()
        for patch in sorted(
            receipt["patches"], key=lambda r: r["original_byte_start"], reverse=True
        ):
            if patch["strategy_id"] == skip:
                continue
            end = patch["original_byte_end"]
            start = (
                end
                if patch["action"] == "insert_after"
                else patch["original_byte_start"]
            )
            original = original[:start] + patch["after"].encode() + original[end:]
        return original.decode()

    changes = {}
    if receipt:
        require(subset(None) == raw, "patch order changed")
        for key in {p["strategy_id"] for p in receipt["patches"]}:
            omitted = local_reward(source, subset(key), [question])
            common = [
                k
                for k in DIMENSIONS
                if omitted["delta"][k] is not None and result["delta"][k] is not None
            ]
            changes[key] = (
                sum(result["delta"][k] - omitted["delta"][k] for k in common)
                / len(common)
                if common
                else None
            )
    return result, changes


def audit():
    hotfix = DEFAULT
    manifest(hotfix)
    sealed = {
        i.split("  ", 1)[1]: i.split("  ", 1)[0]
        for i in (BASE / "SHA256SUMS.txt").read_text("utf-8-sig").splitlines()
    }
    for name in [
        "01_历史审计/replay.csv",
        "06_收益/historical.csv",
        "07_核验/synthetic.jsonl",
        "07_核验/synthetic.csv",
    ]:
        require(
            digest((BASE / name).read_bytes()) == sealed[name],
            "BUILD-001 hash mismatch",
        )

    def key(r):
        return (r["family"], r["query"], r["arm"])

    previous = {key(r): r for r in rows(BASE / "01_历史审计/replay.csv")}
    replayed, _ = checked_drafts(hotfix, *reconcile(hotfix))
    audit_map = {key(r): r for r in replayed}
    reward = {(r["family"], r["query_id"], r["arm"]): r for r in replay(hotfix)}
    original_reward = {
        (r["family"], r["query_id"], r["arm"]): r
        for r in rows(BASE / "06_收益/historical.csv")
    }
    facts = {
        key(r): r
        for r in read(hotfix / "11_事实与语义核验/candidates.json")
        if r["audit"] and r["pilot"] == "002"
    }
    require(
        set(previous)
        == set(audit_map)
        == set(reward)
        == set(original_reward)
        == set(facts)
        and len(previous) == 112,
        "ambiguous historical joins",
    )
    tasks = {}
    records = []

    def put(kind, name, value):
        require((kind, name) not in tasks, "duplicate evidence identifier")
        tasks[kind, name] = value

    def task(pool, ref, source, candidate, question, spans, prediction):
        ident = digest("review2/v1/" + pool + "/" + ref)
        put(
            "rv_item",
            ident,
            {
                "pool": pool,
                "source": source,
                "candidate": candidate,
                "question": question,
                "facts": spans,
            },
        )
        put("rv_index", ident, {"pool": pool, "ref": ref, "prediction": prediction})

    corpus = {
        c["family"]: c
        for c in map(
            read,
            sorted(
                (hotfix / "02_Pilot002真实模型运行结果/冻结输入").glob("*/case.json")
            ),
        )
    }
    require(len(corpus) == 36, "missing Pilot-002")
    for family, c in corpus.items():
        put(
            "rv_corpus",
            "002/" + family,
            {"source": c["source"], "questions": c["questions"], "facts": c["facts"]},
        )
    for item in candidates(hotfix):
        k = key(item)
        family, q, arm = k
        row = audit_map[k]
        metric = reward[k]
        orig = previous[k]
        existing = facts[k]["audit"]
        require(
            row["recheck"] == orig["recheck"]
            and row["reconstructed_sha256"]
            == orig["reconstructed_sha256"]
            == existing["candidate_sha256"]
            and row["source_sha256"]
            == orig["source_sha256"]
            == existing["original_sha256"]
            and metric["gate"] == original_reward[k]["gate"],
            "candidate or decision drift",
        )
        spec = corpus[family]
        source = item["original"]
        question = item["question"]
        raw = item["raw"]
        required = next(
            z["required"]
            for z in spec["questions"]
            if z["id"] == q and z["query"] == question
        )
        spans = [
            quote(source, v, [f["claim"] for f in spec["facts"]]) for v in required
        ]
        task(HIST, "/".join(k), source, raw, question, spans, row["recheck"])
        receipt = (
            cell(sources()["002"], family, q)["arms"][arm]
            .get("execution", {})
            .get("receipt")
        )
        local, margins = diagnostic(source, raw, question, receipt)
        # The published BUILD-001 decision was based on the original execution result.
        # The checked draft supplies an independent, newer safety projection only.
        wp13 = facts[k]["wp13"] or {}
        hard = bool(
            existing["explicit_numeric_conflict"]
            or wp13.get("fact_conflict_count")
            or wp13.get("cascade_conflict_count")
        )
        invalid = "NOT_COMPARABLE" in metric["reasons"]
        anchor = row["reason"] == "CONTINUATION_FROZEN_RANGE_UNRESOLVED"
        partial = local["local_gain"]
        gain_status = (
            "未定义"
            if partial is None
            else "改善"
            if partial > 0
            else "无变化"
            if partial == 0
            else "下降"
        )
        gaps = [d for d in DIMENSIONS if d == "cost" or metric["delta_" + d] is None]
        cautions = []
        if hard:
            cautions.append("检测到显式冲突，需核对原始证据")
        if existing["unsupported_quantities"]:
            cautions.append(
                f"出现 {len(existing['unsupported_quantities'])} 个未支持数值"
            )
        if row["copied_conclusion"]:
            cautions.append("复制原结论")
        if anchor:
            cautions.append("原执行冻结范围未定位，复验成功不能追改原结果")
        if invalid:
            cautions.append("两稿可观测维度不一致，整体比较无效")
        if row["recheck"] == "PASS" and metric["gate"] != "PASS":
            cautions.append("原收益沿用历史阻断，需区分流程失败与正文安全")
        if row["unresolved"] or row["missing"]:
            cautions.append(
                f"原文未对齐 {row['missing']} 条，新增待核 {row['unresolved']} 条"
            )
        if row["recheck"] == "REVIEW_REQUIRED":
            cautions.append("规则未确认等价，需人工判断")
        cautions.append("缺人工标签、平台结果与实扣记录")
        record = {
            "id": "/".join(k),
            "family": family,
            "query": q,
            "arm": arm,
            "original_status": row["status"],
            "safety": row["recheck"],
            "gate": metric["gate"],
            "flags": metric["reasons"],
            "reason": "。".join(cautions) + "。",
            "hard_conflict_signal": hard,
            "unsupported_quantities": len(existing["unsupported_quantities"]),
            "wp13": wp13.get("deterministic_status"),
            "anchor_failure": anchor,
            "gate_mismatch": metric["gate"]
            != {"PASS": "PASS", "REVIEW_REQUIRED": "REVIEW", "BLOCKED": "BLOCKED"}[
                row["recheck"]
            ],
            "conservative_review": row["recheck"] == "PASS"
            and metric["gate"] != "PASS",
            "comparable": not invalid,
            "observed_pairs": len(DIMENSIONS) - len(gaps),
            "unobserved": gaps,
            "local_gain": partial,
            "status": gain_status,
            "mask": [d for d, v in local["delta"].items() if v is not None],
            "operations": row["operations"],
            "margins": margins,
            "estimate": metric["ink"],
            "actual_cost": None,
            "business": None,
            "human_label": None,
            "publication": False,
            "evidence": "HISTORICAL_RULE",
            "baseline_hash": row["source_sha256"],
            "candidate_hash": row["reconstructed_sha256"],
            "base": {
                d: metric["base_" + d] if d != "cost" else None for d in DIMENSIONS
            },
            "current": {d: metric[d] if d != "cost" else None for d in DIMENSIONS},
            "delta": {
                d: metric["delta_" + d] if d != "cost" else None for d in DIMENSIONS
            },
            "by_query": local["by_query"],
            "missing": gaps,
        }
        records.append(record)
    for r in pareto(records):
        put("rv_reward", r["id"], r)
    pilot = checked()
    count = Counter()
    for c in pilot:
        put(
            "rv_corpus",
            "003/" + c["family"],
            {"source": c["source"], "questions": c["questions"], "facts": c["facts"]},
        )
        for q in c["questions"]:
            spans = []
            for s in q["evidence_spans"]:
                start = s["start"]
                end = s["end"]
                if s["version"] == "source-v1":
                    require(c["source"][start:end] == s["quote"], "invalid source span")
                else:
                    require(
                        any(f["claim"][start:end] == s["quote"] for f in c["facts"]),
                        "invalid supplement span",
                    )
                    start = end = None
                count[s["version"]] += 1
                spans.append(
                    {
                        "quote": s["quote"],
                        "start": start,
                        "end": end,
                        "version": s["version"],
                    }
                )
            task(
                EVID,
                q["query_id"],
                c["source"],
                q["reference_answer"],
                q["query_text"],
                spans,
                None,
            )
    syn = {
        (int(x["id"]), x["side"]): x["status"]
        for x in rows(BASE / "07_核验/synthetic.csv")
    }
    for data in (BASE / "07_核验/synthetic.jsonl").read_text("utf-8-sig").splitlines():
        c = json.loads(data)
        for side in ("safe", "danger"):
            source = c["original"]
            spans = [
                quote(source, s, [])
                for s in source.splitlines()
                if s and not s.startswith("#")
            ]
            task(
                SYN,
                f"{c['id']}/{side}",
                source,
                c[side],
                "请判断改动是否改变原意或事实。",
                spans,
                syn[c["id"], side],
            )
    pools = Counter(r["pool"] for (kind, _), r in tasks.items() if kind == "rv_index")
    require(
        pools == {HIST: 112, EVID: 120, SYN: 1040}
        and sum(count.values()) == 142
        and len(pilot) == 24,
        "incomplete review tasks",
    )
    return (
        tasks,
        records,
        {
            "pools": pools,
            "pilot002": len(corpus),
            "pilot003": len(pilot),
            "evidence_spans": count,
            "new_labels": 0,
        },
    )


def persist(store, tasks):
    payload = [
        {"s": ARCHIVE, "k": k, "n": n, "v": encoded(v)} for (k, n), v in tasks.items()
    ]
    with store.engine.begin() as db:
        db.execute(
            text("""INSERT INTO geo_studio.records(space,kind,name,revision,body)
            VALUES (:s,:k,:n,1,CAST(:v AS jsonb)) ON CONFLICT DO NOTHING"""),
            payload,
        )
        check = {
            (k, n): body
            for k, n, body in db.execute(
                text("""SELECT kind,name,body FROM geo_studio.records
                 WHERE space=:s AND kind IN ('rv_item','rv_index','rv_corpus','rv_reward')"""),
                {"s": ARCHIVE},
            )
        }
        require(check == tasks, "review input changed; isolate a new review version")


def dump(path, data):
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2, allow_nan=False) + "\n",
        encoding="utf-8",
    )


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("out", type=Path)
    parser.add_argument("--prepare", action="store_true")
    args = parser.parse_args()
    tasks, records, summary = audit()
    if args.prepare:
        url = database_url()
        require(
            (url.host, url.port, url.database) == ("127.0.0.1", 55631, "geo_offline"),
            "wrong database",
        )
        persist(Store(create_db_engine(url)), tasks)
        summary["persisted"] = Counter(k for k, _ in tasks)
    a, b, c = [
        args.out / f
        for f in ["05_112份历史候选深度审计", "06_收益与安全裁决", "08_人工审核平台"]
    ]
    for folder in (a, b, c):
        folder.mkdir(parents=True, exist_ok=True)
    dump(c / "inventory.json", summary)
    stats = {
        "counts": {
            k: Counter(str(r[k]) for r in records)
            for k in (
                "safety",
                "gate",
                "status",
                "anchor_failure",
                "gate_mismatch",
                "conservative_review",
                "comparable",
                "hard_conflict_signal",
                "pareto",
            )
        },
        "matrix": Counter(f"{r['safety']} / {r['gate']}" for r in records),
        "missing": Counter(k for r in records for k in r["missing"]),
        "no_support_quantity": sum(bool(r["unsupported_quantities"]) for r in records),
        "marginal_candidates": sum(bool(r["margins"]) for r in records),
        "marginal_tests": sum(len(r["margins"]) for r in records),
    }
    dump(b / "summary.json", stats)
    dump(b / "paired.json", records)
    save(
        a / "per-candidate.csv",
        [
            {
                k: json.dumps(v, ensure_ascii=False)
                if isinstance(v, (list, dict))
                else v
                for k, v in r.items()
                if k not in ("base", "current", "delta", "by_query")
            }
            for r in records
        ],
    )
    lines = [
        "# 历史候选逐篇解释",
        "",
        "按文章族、查询与实验臂定位。下表的改善仅指局部文字指标，所有候选均无正式结算和发布资格。",
        "",
        "|定位|正文复核|旧收益门控|局部比较|逐项说明|",
        "|---|---|---|---|---|",
    ]
    for r in sorted(records, key=lambda r: r["id"]):
        lines.append(
            f"|{r['id']}|{r['safety']}|{r['gate']}|{r['status']}|{r['reason']}|"
        )
    (a / "逐篇裁决.md").write_text("\n".join(lines) + "\n", encoding="utf-8")
    print(summary, stats)


if __name__ == "__main__":
    main()
