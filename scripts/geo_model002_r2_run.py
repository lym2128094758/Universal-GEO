"""Use WP07 and the original isolated WP12/13 lane for Pilot-003 and separate capability probes."""

import argparse
import json
from contextlib import closing
from pathlib import Path
from sqlite3 import connect
from uuid import uuid5

from scripts import geo_model002_r1_run as r1
from scripts.geo_model002_r1_corpus import checked_cases
from scripts.geo_model002_r1_report import table
from scripts.geo_model002_r2_corpus import checked
from scripts.geo_model002_rate_limit import prepare_retry

PROBES = ("补充操作模拟", "自包含补充模拟")
LIVE = "09_五组真实实验/live"
READY = "09_五组真实实验/prepared-v3"
JOINT = "15_联合查询优化实验/live"
SPECIAL = "07_18条策略执行矩阵/special"
REVIEW = "06_必要证据与金标审查/independent"
CONTROLS = "01_R1独立复核/intent"


def input_case(case, joint=False):
    # The editing lane receives only source, authorized materials and user questions.
    targets = [q for q in case["questions"] if q["answerability"] == "SOURCE"]
    if joint:
        text = "请同时回应以下问题，保持一篇连贯文章，避免重复。" + " ".join(
            q["query_text"] for q in targets
        )
        query = {"id": "joint", "query": text, "intent": "information"}
    else:
        q = next(x for x in targets if x["query_id"] == case["focus"])
        query = {"id": q["query_id"], "query": q["query_text"], "intent": q["intent"]}
    # The continuation checkpoint verifies whole WP08 block hashes, including surrounding sentences.
    blocks = [
        line
        for line in case["source"].splitlines()
        if line and not line.startswith("#")
    ]
    frozen = []
    for sentence in case["frozen"]:
        (block,) = (item for item in blocks if sentence in item)
        frozen.append(block)
    return {
        k: case[k]
        for k in ("id", "title", "industry", "owner", "source", "facts", "article_type")
    } | {"questions": [query], "frozen": frozen}


def intent_study(session, root):
    rows = []
    for case in checked_cases():
        policy, _, _ = r1.case_setup(session, case)
        q = case["questions"][0]
        for intent in ("definition", "information"):
            directory = root / case["id"] / intent
            query = q | {"intent": intent}
            qid = r1.retained_query(
                session, case["id"] + ":" + intent, query, native_intent=True
            )
            offer = r1.offers(
                session,
                r1.open_store(r1.TENANT),
                policy,
                policy.original,
                qid,
                query,
                directory,
                (r1.open_slots.MODE,),
            )[0]
            report = offer["report"]
            assert report["query_intent_type"] == intent
            node = next(
                x
                for x in report["candidate_strategy_pool"]
                if x["strategy_id"] == "STR_CORE_0005"
            )
            rows.append(
                {
                    "family": case["id"],
                    "query": q["query"],
                    "intent": intent,
                    "definition_guard": next(
                        x["truth"]
                        for x in node["conditions"]
                        if x["field"] == "query.intent_type"
                    ),
                    "missing": " ".join(node["missing_fact_types"]),
                    "eligible": node["candidate_eligible"],
                    "selected": " ".join(report["selected_strategies"]),
                }
            )
    table(root.parent / "同文同题意图对照.csv", rows)
    print("intent", len(rows), flush=True)


def cross_check(session, case, root, journal):
    """Separate request, no generation prompt, no access to a previous model answer."""
    scoped = input_case(case)
    policy, source, approved = r1.case_setup(session, scoped)
    folder = root / case["id"]
    folder.mkdir(exist_ok=True)
    model, gateway = r1.research_gateway(session, policy.project, folder, journal)
    questions = [
        {
            k: q[k]
            for k in (
                "query_id",
                "query_text",
                "reference_answer",
                "answerability",
                "evidence_spans",
                "forbidden_claims",
            )
        }
        for q in case["questions"]
    ]
    prompt = "你是独立核对员。逐题检查提问自然度和歧义，答案是否相关，证据是否必要、充分，限定和否定是否保留，原文有无其他合理答案。仅使用给定资料。没证据可以答的题检查是否确实无解。逐题返回 JSON 数组，含 query_id、verdict（OK 或 REVIEW）、reason。"
    trace = uuid5(policy.project, "pilot003-review-v1")
    request = r1.LLMRequest(
        project_id=policy.project,
        trace_id=trace,
        model=model.name,
        task_type="generation",
        messages=(
            r1.Message(role="system", content=prompt),
            r1.Message(
                role="user",
                content=json.dumps(
                    {
                        "source": case["source"],
                        "approved": [x["claim"] for x in approved],
                        "questions": questions,
                    },
                    ensure_ascii=False,
                ),
            ),
        ),
        material_ids=(source, *(x["material_id"] for x in approved)),
        max_tokens=8192,
        prompt_template_version="Pilot-003-annotation-review-v1",
    )
    result = folder / "review.json"
    if result.exists():
        return
    r1.grant(session, request, model, None, folder / "review-request.json")
    try:
        reply = gateway.generate(r1.TENANT, request)
    except r1.ModelError as exc:
        if exc.code in ("ERR_PROVIDER_HTTP_401", "ERR_PROVIDER_HTTP_403"):
            raise
        r1.save(result, {"status": "FAILED", "reason": exc.code})
        return
    try:
        items = json.loads(reply.text)
        expected = {q["query_id"] for q in case["questions"]}
        if (
            not isinstance(items, list)
            or len(items) != len(expected)
            or {i["query_id"] for i in items} != expected
            or any(
                i["verdict"] not in ("OK", "REVIEW") or not i["reason"] for i in items
            )
        ):
            raise ValueError("Incomplete review")
    except (ValueError, TypeError, KeyError):
        r1.save(result, {"status": "INVALID_REVIEW", "raw": reply.text})
    else:
        r1.save(result, {"status": "MODEL_CROSS_CHECK", "items": items})


def probes(old):
    # Reuse only the separate fictional input fixtures, never their simulated responses.
    for name in PROBES:
        for case in r1.saved(old / "04_新增真实模型执行器" / name / "fixtures.json"):
            if case["id"] in {
                "challenge-r1-ce-04-0",
                "challenge-r1-ce-04-3",
                "challenge-r1-edu-03-0",
                "challenge-r1-sw-04-2",
            }:
                yield case | {
                    "questions": [q for q in case["questions"] if q["id"] == "q2"]
                }


def allow_research_intent(session):
    # Only the separate, loopback Pilot-003 databases use this extension.
    with session.engine.begin() as db:
        name = db.scalar(r1.text("SELECT current_database()"))
        if not name.startswith("geo_test_model002_r1_"):
            raise RuntimeError("Unexpected database.")
        constraint = db.scalar(
            r1.text(
                "SELECT pg_get_constraintdef(oid) FROM pg_constraint WHERE conrelid='geo_core.query_clusters'::regclass AND conname='query_clusters_intent_type_check'"
            )
        )
        if not constraint:
            raise RuntimeError("Missing intent constraint.")
        if "'information'" not in constraint:
            db.exec_driver_sql(
                "ALTER TABLE geo_core.query_clusters DROP CONSTRAINT query_clusters_intent_type_check"
            )
            db.exec_driver_sql(
                "ALTER TABLE geo_core.query_clusters ADD CONSTRAINT query_clusters_intent_type_check CHECK (intent_type IN ('definition','comparison','howto','troubleshooting','review','information'))"
            )


def batch(root, cases, mode, live, *, prior=(), resume_rate_limited=False):
    root.mkdir(parents=True, exist_ok=True)
    path = root / "dispatch.sqlite3"
    if live and not path.exists() and any(root.glob("*/provider-*.json")):
        raise RuntimeError("Reconcile original journal before resumption.")
    engine = r1.open_db(root)
    try:
        with engine.connect() as lock:
            if not lock.scalar(r1.text("SELECT pg_try_advisory_lock(3020031)")):
                raise RuntimeError("Another R2 process is active.")
            if (
                live
                and not path.exists()
                and lock.scalar(
                    r1.text("SELECT to_regclass('geo_core.cost_ledger') IS NOT NULL")
                )
                and lock.scalar(
                    r1.text(
                        "SELECT EXISTS(SELECT 1 FROM geo_core.cost_ledger WHERE tenant_id=:tenant)"
                    ),
                    {"tenant": r1.TENANT},
                )
            ):
                raise RuntimeError("Missing dispatch journal.")
            journal = r1.AttemptJournal(path) if live else None
            if resume_rate_limited:
                prepare_retry(root)
            if live:
                with closing(connect(path)) as db:
                    if db.execute(
                        "SELECT count(*) FROM attempts WHERE state IN ('pending','unknown')"
                    ).fetchone()[0]:
                        print(
                            "存在待对账请求。网关保留原状态，只继续其余请求。",
                            flush=True,
                        )
            with r1.pilot_session(engine, root / ".objects") as session:
                if mode in {"focus", "joint", "intent"}:
                    allow_research_intent(session)
                if mode == "intent":
                    intent_study(session, root)
                    return
                for case in cases:
                    try:
                        if mode == "review":
                            cross_check(session, case, root, journal)
                        else:
                            r1.run_case(
                                session,
                                case,
                                root,
                                live,
                                journal,
                                native_intent=mode != "special",
                            )
                    except r1.ContentError as exc:
                        r1.save(
                            root / case["id"] / "setup-failure.json",
                            {
                                "status": "FAILED",
                                "reason": exc.code,
                                "stage": exc.message,
                            },
                        )
                        print("FAILED", case["id"], exc.code, flush=True)
                    finally:
                        if live:
                            r1.show_progress(root, r1.ledger(session, root), prior)
                    print(mode, case["id"], flush=True)
    finally:
        engine.dispose()


JOINT_READY = "15_联合查询优化实验/prepared-v3"
SPECIAL_READY = "07_18条策略执行矩阵/prepared-v3"


def main():
    p = argparse.ArgumentParser()
    p.add_argument("out", type=Path)
    p.add_argument("old", type=Path)
    p.add_argument("--live", action="store_true")
    p.add_argument("--resume-rate-limited", action="store_true")
    args = p.parse_args()
    if args.resume_rate_limited and not args.live:
        p.error("Rate-limit recovery requires live mode.")
    cases = checked()
    if not args.live:
        batch(args.out / CONTROLS, [], "intent", False)
        batch(args.out / READY, [input_case(case) for case in cases], "focus", False)
        batch(
            args.out / JOINT_READY,
            [input_case(case, True) for case in cases],
            "joint",
            False,
        )
        batch(args.out / SPECIAL_READY, list(probes(args.old)), "special", False)
        return
    if not r1.local_config()[2]:
        p.error("Missing local provider configuration.")
    if not all(
        (args.old / r1.RESULTS / c["id"] / q["id"] / "result.json").exists()
        or (args.old / r1.RESULTS / c["id"] / q["id"] / "setup-failure.json").exists()
        for c in checked_cases()
        for q in c["questions"]
    ):
        p.error("Complete frozen Pilot-002 first.")
    prior = [args.old / r1.RESULTS]
    for folder, inputs, mode, label in (
        (LIVE, [input_case(case) for case in cases], "focus", "单目标优化"),
        (SPECIAL, list(probes(args.old)), "special", "策略专项"),
        (JOINT, [input_case(case, True) for case in cases], "joint", "联合查询优化"),
        (REVIEW, cases, "review", "独立标注审查"),
    ):
        root = args.out / folder
        print(f"Pilot-003 · {label}", flush=True)
        batch(
            root,
            inputs,
            mode,
            True,
            prior=prior,
            resume_rate_limited=args.resume_rate_limited,
        )
        prior.append(root)


if __name__ == "__main__":
    main()
