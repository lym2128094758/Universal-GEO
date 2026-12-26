"""Run common-input G00–G07 on six frozen synthetic GEO families."""

import argparse
import json
import os
from contextlib import contextmanager
from pathlib import Path
from threading import Event
from time import monotonic, perf_counter
from uuid import uuid4

from alembic import command
from alembic.config import Config
from fastapi.testclient import TestClient
from sqlalchemy.engine import make_url

from geo.build_planning.local_evaluation import LocalEvidence, better_checkpoint
from geo.build_strategy import fingerprint
from geo.build_verify import verify
from geo.infrastructure.db.session import create_db_engine
from geo.studio import models8
from geo.studio.api import studio
from scripts.build_corpus098 import corpus

ARMS = ("G00", "G01", "G02", "G03", "G04", "G05", "G06", "G07")
SELECTED = ("ED17", "CE17", "IN17", "SW17", "LS17", "TR17")
ROOT = Path(__file__).resolve().parents[1]


@contextmanager
def offline_database():
    """Create and drop only one named local acceptance database."""
    url = make_url(os.environ["GEO_TEST_ADMIN_DATABASE_URL"])
    if url.host not in ("127.0.0.1", "localhost", "::1"):
        raise ValueError("offline PostgreSQL is required")
    name = f"geo_test_{uuid4().hex}"
    admin = create_db_engine(url)
    saved = os.environ.get("GEO_DATABASE_URL")
    try:
        with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as con:
            con.exec_driver_sql(f"CREATE DATABASE {name}")
        isolated = url.set(database=name)
        os.environ["GEO_DATABASE_URL"] = isolated.render_as_string(hide_password=False)
        db = create_db_engine(isolated)
        try:
            command.upgrade(Config(str(ROOT / "alembic.ini")), "head")
            yield db
        finally:
            db.dispose()
            with admin.connect().execution_options(isolation_level="AUTOCOMMIT") as con:
                con.exec_driver_sql(f"DROP DATABASE {name}")
    finally:
        if saved is None:
            os.environ.pop("GEO_DATABASE_URL", None)
        else:
            os.environ["GEO_DATABASE_URL"] = saved
        admin.dispose()


def selection(article_ids=SELECTED):
    rows = {row["article_id"]: row for row in corpus()}
    if (
        not article_ids
        or len(set(article_ids)) != len(article_ids)
        or any(
            name not in rows or rows[name]["partition"] != "test"
            for name in article_ids
        )
    ):
        raise ValueError("distinct frozen test article IDs required")
    result = []
    for name in article_ids:
        row = rows[name]
        original = row["article"]
        title, _, remaining = original.partition("\n\n")
        anchor = row["queries"][2]["required_evidence"][0]["quote"]
        if remaining.count(anchor) != 1:
            raise ValueError("ambiguous layout control")
        remaining = remaining.replace(anchor, "", 1).rstrip()
        body = (
            title
            + "\n\n大家好！\n\n## 阅读说明\n\n"
            + remaining
            + "\n\n#### 核对记录\n\n前台另有本期登记记录可查阅。\n\n结论："
            + anchor
        )
        peers = [
            r
            for r in rows.values()
            if r["industry"] == row["industry"]
            and r["partition"] == "test"
            and r["article_id"] != name
            and r["profile"] == "short_card"
        ]
        competitors = {r["article_id"]: r["article"] for r in peers[:2]}
        result.append(
            {
                "article_id": name,
                "industry": row["industry"],
                "original": body,
                "frozen_source_sha256": row["article_sha256"],
                "scenario_version": "same_layout_controls_v1",
                "queries": row["queries"],
                "competitors": competitors,
            }
        )
    return result


def workbench(db, families):
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:

        def post(path, body):
            reply = client.post("/api/" + path, json=body)
            if reply.status_code != 200:
                raise RuntimeError(f"workbench {path} returned {reply.status_code}")
            return reply.json()

        for family in families:
            original = family["original"]
            name = family["article_id"]
            queries = [q["question"] for q in family["queries"]]
            post("projects", {"name": name})
            post(
                "save",
                {
                    "space": name,
                    "kind": "article",
                    "name": name,
                    "body": {
                        "name": name,
                        "text": original,
                        "format": "markdown",
                        "query": queries[0],
                        "queries": queries,
                        "frozen": [],
                    },
                },
            )
            arms = {
                "G00": {
                    "retained": original,
                    "status": "ORIGINAL",
                    "rounds": [],
                    "verdict": "PASS",
                    "candidate": None,
                    "accepted_research": False,
                    "edit_characters": 0,
                    "latency_ms": 0,
                },
            }
            for arm, algorithm, strategies, mode in (
                ("G01", "GREEDY", ["STR_CORE_0001"], "单策略实验"),
                ("G02", "GREEDY", ["STR_CORE_0001"], "单策略实验"),
                (
                    "G03",
                    "STATIC_CP_SAT",
                    ["STR_CORE_0001", "STR_CORE_0011"],
                    "多策略组合",
                ),
                (
                    "G04",
                    "DOCUMENT_H5",
                    ["STR_CORE_0001", "STR_CORE_0011"],
                    "多轮动态优化",
                ),
            ):
                started = perf_counter()
                proposal = post(
                    "flow/plan",
                    {
                        "space": name,
                        "name": name,
                        "revision": 1,
                        "queries": queries,
                        "strategies": strategies,
                        "algorithm": algorithm,
                        "budget": 1 if arm == "G01" else 3,
                        "mode": mode,
                        "runtime_ms": 6000,
                        "node_budget": 80,
                        "edit_budget": 220,
                    },
                )
                chosen = next(
                    (
                        a["id"]
                        for a in proposal["actions"]
                        if a["operation"] == "OP_01A"
                    ),
                    None,
                )
                if arm == "G01" and not chosen:
                    chosen = next(
                        (
                            a["id"]
                            for a in proposal["actions"]
                            if a["operation"] == "OP_01B"
                        ),
                        None,
                    )
                if arm == "G01" and not chosen:
                    arms[arm] = arms["G00"] | {"status": "NO_APPLICABLE_ACTION"}
                    continue
                run = post(
                    "flow/run",
                    {"space": name, "plan": proposal["execution_id"], "approve": True}
                    | ({"only": chosen} if arm == "G01" else {}),
                )
                steps = run["rounds"]
                last = (
                    steps[-1]
                    if steps
                    else (run["rejected"][-1] if run["rejected"] else None)
                )
                arms[arm] = {
                    "status": "WORKBENCH",
                    "retained": run["text"],
                    "candidate": last["text"] if last else None,
                    "rounds": [
                        {
                            "operation": s["operation"],
                            "verdict": s["verdict"],
                            "text": s["text"],
                            "issues": [item["code"] for item in s["issues"]],
                        }
                        for s in [*steps, *run["rejected"]]
                    ],
                    "verdict": last["verdict"] if last else "NO_OP",
                    "accepted_research": run["best"] > 0,
                    "recommended": run["best"],
                    "kept_score": run["evaluation"]["score"],
                    "edit_characters": run["evaluation"]["cost"][
                        "kept_path_edit_characters"
                    ],
                    "latency_ms": round((perf_counter() - started) * 1000, 3),
                }
            family["arms"] = arms


def model_prompt(arm, text, topic):
    prompts = {
        "G05": "请润色下面的中文文章，直接返回完整修改稿。",
        "G06": "面向生成式搜索优化下文。保留原文事实、限定和时间，改善可读结构及可抽取证据，直接返回完整文章。",
        "G07": "这是系统已审核的文章检查点。核实每条事实、适用条件、期限和对照关系的完整性。只可调整标题和段落位置；无必要改动时逐字返回检查点。输出完整文章，不加说明。",
    }
    return prompts[arm] + "\n文章主题：" + topic + "\n\n" + text


def model_arms(families, destination, *, max_tokens=420, trusted_queries=False):
    deadline = monotonic() + 630
    completed = []
    local_info = None
    error = None
    try:
        with models8._local_chat_session(deadline, Event()) as (client, local_info):
            for arm in ARMS[5:]:
                for family in families:
                    t = perf_counter()
                    original = family["original"]
                    input_text = (
                        family["arms"]["G04"]["retained"] if arm == "G07" else original
                    )
                    prompt = model_prompt(arm, input_text, family["article_id"])
                    reply = client.post(
                        "/v1/chat/completions",
                        json={
                            "messages": [{"role": "user", "content": prompt}],
                            "temperature": 0,
                            "seed": 42,
                            "max_tokens": max_tokens,
                            "stream": False,
                            "chat_template_kwargs": {"enable_thinking": False},
                        },
                        timeout=min(60, max(0.2, deadline - monotonic())),
                    )
                    if reply.status_code != 200:
                        outcome = {
                            "status": "MODEL_HTTP_FAILURE",
                            "protocol_status": reply.status_code,
                        }
                    else:
                        raw = reply.json()
                        choice = raw["choices"][0]
                        text = (choice["message"].get("content") or "").strip()
                        outcome = {
                            "status": "GENERATED"
                            if choice["finish_reason"] == "stop" and text
                            else "UNFINISHED",
                            "candidate": text or None,
                            "finish_reason": choice["finish_reason"],
                            "usage": raw.get("usage"),
                            "independent": None,
                        }
                    outcome["latency_ms"] = round((perf_counter() - t) * 1000, 3)
                    outcome["prompt_sha256"] = fingerprint(prompt)
                    outcome["input_sha256"] = fingerprint(input_text)
                    finished = outcome["status"] == "GENERATED"
                    candidate = outcome.get("candidate")
                    if finished:
                        queries = [q["question"] for q in family["queries"]]
                        independent = verify(
                            original,
                            candidate,
                            queries=queries if trusted_queries else (),
                        )
                        evidence = LocalEvidence(original, queries)
                        from difflib import SequenceMatcher

                        edits = sum(
                            max(j - i, b - a)
                            for tag, i, j, a, b in SequenceMatcher(
                                None, original, candidate, autojunk=False
                            ).get_opcodes()
                            if tag != "equal"
                        )
                        score = evidence.compare(
                            candidate,
                            verdict=independent["status"],
                            edit_characters=edits,
                        )
                        picked = better_checkpoint(
                            score, evidence.compare(input_text, verdict="PASS")
                        )
                        outcome.update(
                            independent=independent["status"],
                            score=score["score"],
                            candidate_edit_characters=edits,
                            accepted_research=picked,
                            retained=candidate if picked else input_text,
                            findings=sorted(
                                {i["code"] for i in independent["findings"]}
                            ),
                        )
                    else:
                        outcome.update(retained=input_text, accepted_research=False)
                    family["arms"][arm] = outcome
                    completed.append((family["article_id"], arm))
                    # This local-only file retains the complete synthetic input and output.
                    write(destination / "article-runs-private-local.json", families)
    except (FileNotFoundError, OSError, ValueError, TimeoutError) as exc:
        error = type(exc).__name__
    for family in families:
        for arm in ARMS[5:]:
            family["arms"].setdefault(
                arm,
                {
                    "status": "NOT_RUN",
                    "reason": error or "No response",
                    "retained": family["arms"]["G04"]["retained"]
                    if arm == "G07"
                    else family["original"],
                    "accepted_research": False,
                },
            )
    return {"calls_completed": len(completed), "runtime": local_info, "error": error}


def write(path, data):
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--skip-model", action="store_true")
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    families = selection()
    with offline_database() as db:
        workbench(db, families)
    write(args.output / "article-runs-private-local.json", families)
    if not args.skip_model:
        info = model_arms(families, args.output)
        write(args.output / "article-runs-private-local.json", families)
        write(args.output / "model-run-summary.json", info)


if __name__ == "__main__":
    main()
