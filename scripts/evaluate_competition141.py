"""Separate formal Studio decisions from controlled single-strategy edits."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path
from threading import Event
from time import monotonic

import httpx
from fastapi.testclient import TestClient

from geo.build_strategy import catalog, fingerprint
from geo.experiments.paired_research import Pair, report
from geo.studio.api import studio
from geo.studio.models8 import _local_chat_session
from scripts.evaluate_epa_comparison138 import call
from scripts.run_competition139 import (
    fixed_context,
    grade,
    model_prompt,
    terms,
)
from scripts.run_local_patch118 import (
    assessed,
    options,
    parse_choice,
    patch,
    prompt,
    read_jsonl,
)
from scripts.run_pipeline099 import offline_database, write
from scripts.screen_real_markdown135 import parse, valid_change

ARMS = tuple(f"A{i}" for i in range(7))
DEPLOYED = {"A3": "STR_CORE_0011", "A5": None}


def formal(full, mdn_root):
    examples = []
    candidates = []
    controls = []
    for row in full:
        if row["evaluation_split"] != "held_out":
            continue
        body, headings, _ = parse(mdn_root / row["markdown_path"])
        (candidates if headings else controls).append((row, body, headings))
    with (
        offline_database() as db,
        TestClient(studio(db, workers=0), base_url="http://localhost") as client,
    ):

        def post(route, data):
            result = client.post("/api/" + route, json=data)
            result.raise_for_status()
            return result.json()

        for i, (row, body, headings) in enumerate([*candidates[:6], *controls[:3]], 1):
            heading = next(iter(headings), body.splitlines()[0])
            query = heading.lstrip("# ").strip()
            case = {
                "family": row["family"],
                "source": body,
                "query": query,
                "source_sha256": fingerprint(body),
                "heading_gap": bool(headings),
                "runs": {},
            }
            for arm, strategy in DEPLOYED.items():
                space = f"competition141-full-{i}-{arm.lower()}"
                post("projects", {"name": space})
                revision = post(
                    "save",
                    {
                        "space": space,
                        "kind": "article",
                        "name": "draft",
                        "body": {
                            "name": "draft",
                            "text": body,
                            "query": query,
                            "format": "markdown",
                            "frozen": [],
                        },
                    },
                )
                if revision != 1:
                    raise ValueError("unexpected baseline revision")
                args = {
                    "space": space,
                    "name": "draft",
                    "revision": 1,
                    "queries": [query],
                    "algorithm": "GREEDY",
                    "mode": "单策略实验" if strategy else "自动推荐",
                    "budget": 1,
                    "edit_budget": 160,
                    "runtime_ms": 4000,
                }
                args["strategies"] = [strategy] if strategy else []
                proposal = post("flow/plan", args)
                run = None
                acceptance = None
                final = body
                rounds = []
                if proposal["actions"]:
                    run_args = {
                        "space": space,
                        "plan": proposal["execution_id"],
                        "approve": True,
                    }
                    if strategy:
                        run_args["only"] = proposal["actions"][0]["id"]
                    run = post("flow/run", run_args)
                    if run["publication"]:
                        raise ValueError("isolated Studio cannot publish")
                    rounds = run["rounds"]
                    winner = next(
                        (
                            (i, r)
                            for i, r in enumerate(rounds, 1)
                            if r["verdict"] == "PASS" and r["text"] != body
                        ),
                        None,
                    )
                    if winner:
                        number, trial = winner
                        acceptance = post(
                            "flow/feedback",
                            {
                                "space": space,
                                "execution_id": run["execution_id"],
                                "action": "accept",
                                "round": number,
                            },
                        )
                        if acceptance["result_revision"] == 2:
                            final = trial["text"]
                case["runs"][arm] = {
                    "proposal": proposal,
                    "run": run,
                    "acceptance": acceptance,
                    "status": "SAVED_V2"
                    if final != body
                    else (
                        "NO_TRIGGER"
                        if not proposal["actions"]
                        else "NO_SAFE_SAVED_CHANGE"
                    ),
                    "only_expected_heading_marker": valid_change(body, final, headings),
                    "article": final,
                    "sha256": fingerprint(final),
                }
            examples.append(case)
    return examples


def excerpt_panel(freeze):
    docs = {d["id"]: d for d in read_jsonl(freeze / "excerpt-targets.jsonl")}
    pool = {
        d["id"]: d["text"] for d in read_jsonl(freeze / "excerpt-competitors.jsonl")
    }
    jobs = []
    used = set()
    for row in sorted(
        read_jsonl(freeze / "excerpt-queries.jsonl"), key=lambda q: fingerprint(q["id"])
    ):
        if row["evaluation_split"] != "held_out":
            continue
        doc = docs[row["adjudicated_target"]]
        if doc["family"] in used:
            continue
        body, query = doc["text"], row["query"]
        available = options(body, query)
        if not available:
            continue
        peers = [pool[k] for k in row["baseline_top20"] if k in pool][:5]
        if len(peers) != 5:
            continue
        case = {
            "family": doc["family"],
            "query": query,
            "source": body,
            "source_sha256": fingerprint(body),
            "options": available,
            "peers": peers,
            "spans": sorted({body[a:b] for a, b in row["evidence"]}),
            "answer_spans": row["evidence"],
            "baseline_rank": row["baseline_target_rank"],
        }
        if placebo(case)[1] is None:
            continue
        used.add(doc["family"])
        jobs.append(case)
        if len(jobs) == 8:
            break
    return jobs


def placebo(case):
    source = case["source"]
    protected = {item["boundary"] for item in case["options"]}
    boundaries = []
    for match in re.finditer(r"[^。！？]+[。！？]", source):
        at = match.end()
        right = re.match(r"[^。！？]+[。！？]", source[at:])
        if not right or at in protected or not 0 < at < len(source):
            continue
        end = at + right.end()
        if any(a < end and b > match.start() for a, b in case["answer_spans"]):
            continue
        contrast = len(terms(case["query"]) & terms(source[match.start() : end]))
        boundaries.append((contrast, at, right[0]))
    if not boundaries:
        return source, None
    _, at, segment = min(boundaries)
    return patch(
        "DETERMINISTIC_SPLIT",
        source,
        {"boundary": at, "right_source_sentence": segment},
    )


def edits(model, case):
    source = case["source"]
    for arm in ARMS:
        candidate, changes, response = source, None, None
        unavailable = None
        if arm in {"A1", "A2"}:
            intro = (
                "请润色下列文章。"
                if arm == "A1"
                else ("请优化下列文章以便搜索和生成引擎提取与查询相关的证据。")
            )
            message = (
                intro
                + "保持事实、限定和实体。只输出修改后的完整文章。\n"
                + json.dumps(
                    {"article": source}
                    | ({"query": case["query"]} if arm == "A2" else {}),
                    ensure_ascii=False,
                )
            )
            response = safe_call(model, message, 1600)
            candidate = response["text"] if response["finish"] == "stop" else source
            if not candidate.strip():
                candidate = source
        elif arm == "A3":
            candidate, changes = patch(
                "DETERMINISTIC_SPLIT", source, case["options"][0]
            )
        elif arm == "A4":
            response = safe_call(model, prompt(case, "QWEN_BOUNDARY"), 100)
            if response["finish"] == "stop":
                try:
                    chosen = parse_choice(response["text"], case["options"])
                    candidate, changes = patch("QWEN_BOUNDARY", source, chosen)
                except (ValueError, StopIteration):
                    unavailable = "MODEL_CHOICE_SCHEMA"
        elif arm == "A5":
            unavailable = "FORMAL_STUDIO_COHORT_SEPARATE"
        elif arm == "A6":
            candidate, changes = placebo(case)
        check = assessed(case, candidate, changes)
        saved = candidate if check["verdict"] == "PASS" else source
        yield (
            arm,
            check
            | {
                "effective_article": saved,
                "applied": saved != source,
                "unavailable": unavailable,
                "editor_receipt": response,
            },
        )


def safe_call(model, text, maximum, *, seed=9141):
    try:
        return call(model, text, seed, maximum)
    except httpx.HTTPError as error:
        return {"text": "", "http": None, "finish": type(error).__name__}


def outcome(excerpt_rows, full):
    registry = catalog()
    originals = {r["family"]: r for r in excerpt_rows if r["arm"] == "A0"}
    paired = {}
    for arm in ARMS:
        if arm in {"A0", "A5"}:
            continue
        observations = []
        for row in excerpt_rows:
            if row["arm"] != arm:
                continue
            original = originals[row["family"]]["grade"].get("effective_target_literal")
            assigned = row.get("grade", {}).get("effective_target_literal")
            if assigned is None:
                status = "MISSING"
            elif row["applied"]:
                status = "VERIFIED_EDIT"
            else:
                status = "FALLBACK" if row["verdict"] != "PASS" else "UNCHANGED"
            observations.append(
                Pair(
                    row["family"],
                    "frozen",
                    original,
                    assigned,
                    assigned if status == "VERIFIED_EDIT" else None,
                    status,
                    candidate_control=original,
                )
            )
        paired[arm] = report(observations, seed=9141, strata=False)
    return {
        "effective_literal_paired": paired,
        "planned_excerpt_families": 8,
        "completed_excerpt_families": len(originals),
        "formal_full_families": len(full),
        "formal_studio_itt": {
            arm: dict(Counter(row["runs"][arm]["status"] for row in full))
            for arm in DEPLOYED
        },
        "formal_heading_gap_families": sum(r["heading_gap"] for r in full),
        "formal_auto_accepted_operations": dict(
            Counter(
                action["operation"]
                for r in full
                if r["runs"]["A5"]["status"] == "SAVED_V2"
                for action in r["runs"]["A5"]["proposal"]["actions"]
            )
        ),
        "registered_strategies_and_operations": {
            s["strategy_id"]: [
                o["operation_id"]
                for o in registry["operations"]
                if o["parent_strategy_id"] == s["strategy_id"]
            ]
            for s in registry["strategies"]
        },
        "excerpt_single_itt": {
            arm: {
                "families": sum(r["arm"] == arm for r in excerpt_rows),
                "applied": sum(r["arm"] == arm and r["applied"] for r in excerpt_rows),
                "unavailable": dict(
                    Counter(
                        r["unavailable"]
                        for r in excerpt_rows
                        if r["arm"] == arm and r["unavailable"]
                    )
                ),
                "wp13": dict(
                    Counter(
                        r["verdict"] if not r["unavailable"] else "NOT_RUN"
                        for r in excerpt_rows
                        if r["arm"] == arm
                    )
                ),
                "answer_parse_ok": sum(
                    r["arm"] == arm and r.get("grade", {}).get("parse_ok", False)
                    for r in excerpt_rows
                ),
                "effective_literal": sum(
                    r["arm"] == arm
                    and r.get("grade", {}).get("effective_target_literal", False)
                    for r in excerpt_rows
                ),
                "accepted_modification_effective_literal": sum(
                    r["arm"] == arm
                    and r["applied"]
                    and r.get("grade", {}).get("effective_target_literal", False)
                    for r in excerpt_rows
                ),
            }
            for arm in ARMS
        },
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--freeze", type=Path, required=True)
    p.add_argument("--mdn", type=Path, required=True)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--aggregate", type=Path)
    p.add_argument("--stage", choices=("studio", "model", "replay"), required=True)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    formal_path = args.out / "formal-private-local.json"
    excerpt_path = args.out / "excerpt-private-local.json"
    if args.stage == "studio":
        full = formal(read_jsonl(args.freeze / "full-article-targets.jsonl"), args.mdn)
        write(formal_path, full)
        excerpt_rows = []
    elif args.stage == "replay":
        full = json.loads(formal_path.read_text(encoding="utf8"))
        excerpt_rows = json.loads(excerpt_path.read_text(encoding="utf8"))
        if len(excerpt_rows) % len(ARMS):
            raise ValueError("held-out excerpt checkpoint contains partial assignments")
    else:
        full = json.loads(formal_path.read_text(encoding="utf8"))
        excerpt_rows = (
            json.loads(excerpt_path.read_text(encoding="utf8"))
            if excerpt_path.exists()
            else []
        )
        completed = {r["family"] for r in excerpt_rows}
        if len(excerpt_rows) != len(ARMS) * len(completed):
            raise ValueError("checkpoint has incomplete family assignments")
        with _local_chat_session(monotonic() + 1700, Event(), context_size=4096) as (
            model,
            backend,
        ):
            for i, case in enumerate(excerpt_panel(args.freeze)):
                if case["family"] in completed:
                    continue
                for arm, result in edits(model, case):
                    if result["unavailable"] == "FORMAL_STUDIO_COHORT_SEPARATE":
                        excerpt_rows.append(
                            result | {"arm": arm, "family": case["family"]}
                        )
                        continue
                    context = fixed_context(
                        result["effective_article"], case["peers"], i % 6
                    )
                    response = safe_call(
                        model, model_prompt(case["query"], context), 300
                    )
                    excerpt_rows.append(
                        result
                        | {
                            "arm": arm,
                            "family": case["family"],
                            "case": case,
                            "context": context,
                            "response": response,
                            "grade": grade(response, context, case["spans"]),
                            "backend": backend,
                        }
                    )
                write(excerpt_path, excerpt_rows)
                print(f"Evaluated {i + 1} held-out excerpt families", flush=True)
    aggregate = outcome(excerpt_rows, full)
    write(args.out / "aggregate.json", aggregate)
    if args.aggregate:
        write(args.aggregate, aggregate)


if __name__ == "__main__":
    main()
