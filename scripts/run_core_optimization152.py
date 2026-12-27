"""Freeze fresh natural source articles and compare editing dispositions locally."""

import argparse
import json
from collections import Counter
from pathlib import Path
from threading import Event
from time import monotonic

import httpx
from fastapi.testclient import TestClient

from geo.build_strategy import fingerprint
from geo.build_verify import verify
from geo.experiments.local_pilot_retrieval import rank
from geo.studio import core_rewrite, models8
from geo.studio.api import studio
from geo.studio.intelligence import diagnose
from geo.studio.opportunities import opportunities
from scripts.evaluate_competition141 import safe_call
from scripts.evaluate_real119 import shown
from scripts.run_competition139 import fixed_context, grade, model_prompt, terms
from scripts.run_local_patch118 import read_jsonl
from scripts.run_pipeline099 import offline_database, write

ARMS = ("A", "B", "C", "D", "E", "F")


def freeze(dataset, prior):
    previous = {d["family"] for d in read_jsonl(prior / "excerpt-targets.jsonl")}
    previous.update(
        r["family"] for r in read_jsonl(prior / "excerpt-competitors.jsonl")
    )
    docs = [
        d
        for d in read_jsonl(dataset / "documents.jsonl")
        if d["dataset"] == "cmrc"
        and d["family"] not in previous
        and 270 <= len(d["text"]) <= 1000
    ]
    queries = {
        r["id"]: r["query"]
        for r in read_jsonl(dataset / "queries.jsonl")
        if r["dataset"] == "cmrc"
    }
    references = {}
    for row in read_jsonl(dataset / "qrels.jsonl"):
        if row["source_answer_spans"]:
            references.setdefault(
                row["document_id"],
                (queries.get(row["query_id"]), row["source_answer_spans"]),
            )
    peers = [
        d
        for d in read_jsonl(prior / "excerpt-competitors.jsonl")
        if d["evaluation_split"] == "held_out"
    ]
    peer_features = {d["id"]: terms(d["text"]) for d in peers}
    seen = set()
    chosen = {"NATURAL": [], "CHALLENGE": [], "CONTROL": [], "NATURAL_RISK": []}
    for doc in sorted(docs, key=lambda d: fingerprint(d["id"])):
        if doc["family"] in seen or doc["id"] not in references:
            continue
        query, spans = references[doc["id"]]
        if not query:
            continue
        source = doc["text"]
        diagnostic = diagnose(source, [query], "text")
        candidates = opportunities(diagnostic)
        planned = core_rewrite.semantic_plan(source, "text", [query], candidates, [])
        if any(
            r["severity"] == "HIGH"
            or r["problem_type"] == "EXPLICIT_BOUNDARY_IN_PARAGRAPH"
            for r in diagnostic["signals"]
        ):
            group = "NATURAL_RISK"
        elif planned["picked"]:
            group = "CHALLENGE"
        elif not diagnostic["signals"]:
            group = "CONTROL"
        else:
            group = "NATURAL"
        if len(chosen[group]) == 3:
            continue
        rivals = sorted(
            peers,
            key=lambda d: (
                -len(terms(query) & peer_features[d["id"]]),
                fingerprint(d["id"]),
            ),
        )[:5]
        seen.add(doc["family"])
        chosen[group].append(
            {
                "family": doc["family"],
                "name": doc["title"],
                "source": source,
                "source_kind": "NATURAL_CMRC_EXCERPT",
                "query": query,
                "spans": sorted({source[a:b] for a, b in spans}),
                "peers": [d["text"] for d in rivals],
                "group": group,
                "source_sha256": fingerprint(source),
                "diagnosis": diagnostic,
                "opportunities": candidates,
                "semantic_plan": planned,
            }
        )
        if all(len(rows) == 3 for rows in chosen.values()):
            break
    return [
        dict(row, case_id=f"CORE-{i:02}")
        for i, row in enumerate(
            [item for cohort in chosen.values() for item in cohort], 1
        )
    ]


def studio_arms(cases):
    with (
        offline_database() as db,
        TestClient(studio(db, workers=0), base_url="http://localhost") as client,
    ):

        def post(route, args):
            response = client.post("/api/" + route, json=args)
            response.raise_for_status()
            return response.json()

        for case in cases:
            name = case["case_id"]
            post("projects", {"name": name})
            post(
                "save",
                {
                    "space": name,
                    "kind": "article",
                    "name": "draft",
                    "body": {
                        "name": "draft",
                        "text": case["source"],
                        "query": case["query"],
                        "format": case.get("format", "text"),
                        "frozen": [],
                    },
                },
            )
            for arm, steps, algo, chosen_mode in (
                ("D", 1, "GREEDY", "自动推荐"),
                ("F", 2, "DOCUMENT_H2", "多轮动态优化"),
            ):
                response = post(
                    "flow/plan",
                    {
                        "space": name,
                        "name": "draft",
                        "revision": 1,
                        "queries": [case["query"]],
                        "strategies": [],
                        "algorithm": algo,
                        "budget": steps,
                        "runtime_ms": 4500,
                        "edit_budget": 270,
                        "mode": chosen_mode,
                    },
                )
                run = post(
                    "flow/run",
                    {"space": name, "plan": response["execution_id"], "approve": True},
                )
                if run["publication"]:
                    raise ValueError("offline acceptance must hold publication")
                case["arms"][arm] = {
                    "status": run["verdict"],
                    "candidate": next(
                        (
                            r["text"]
                            for r in reversed(run["rounds"])
                            if r["verdict"] == "PASS"
                        ),
                        None,
                    ),
                    "model_calls": 0,
                    "studio": run,
                    "plan": response,
                }


def evaluate(body, case):
    docs = {f"peer{n}": value for n, value in enumerate(case["peers"])}
    docs["target"] = body
    keys = [r["key"] for r in rank(case["query"], docs, None)["bm25"]]
    packed, token_cost = shown(docs, keys[:5], 256)
    return {
        "target_rank": keys.index("target") + 1 if "target" in keys else None,
        "context_tokens": token_cost,
        "literal_anchor": any(
            s in body for key, body in packed if key == "target" for s in case["spans"]
        ),
    }


def model_arms(cases, out):
    with models8._local_chat_session(
        monotonic() + 1800, Event(), context_size=4096
    ) as (model, backend):
        for i, case in enumerate(cases):
            source = case["source"]
            for arm, instruction in (
                ("B", "请润色这篇文章，保持事实及限定。只输出完整修改后的文章。"),
                (
                    "C",
                    "请按给定查询优化本文供生成式搜索准确抽取。保持全部事实与限定，只输出完整正文。",
                ),
            ):
                if arm in case["arms"]:
                    continue
                prompt = (
                    instruction
                    + "\n"
                    + json.dumps(
                        {"正文": source}
                        | ({"查询": case["query"]} if arm == "C" else {}),
                        ensure_ascii=False,
                    )
                )
                response = safe_call(model, prompt, 1150, seed=9152)
                candidate = response["text"] if response["finish"] == "stop" else None
                verdict = (
                    verify(source, candidate, queries=[case["query"]])
                    if candidate
                    else None
                )
                case["arms"][arm] = {
                    "status": verdict["status"] if verdict else "MODEL_UNUSABLE",
                    "candidate": candidate,
                    "model_calls": 1,
                    "verdict": verdict,
                    "response": response,
                    "prompt": prompt,
                    "backend": backend,
                }
            if "E" not in case["arms"]:
                try:
                    case["arms"]["E"] = core_rewrite.execute(
                        source,
                        "text",
                        [case["query"]],
                        [],
                        case["semantic_plan"],
                        local_model=model,
                        backend=backend,
                    )
                except (httpx.HTTPError, ValueError, KeyError) as error:
                    case["arms"]["E"] = {
                        "status": "MODEL_OR_CONTRACT_ERROR",
                        "candidate": None,
                        "model_calls": None,
                        "exception": type(error).__name__,
                    }
            for arm, result in case["arms"].items():
                retained = (
                    result["candidate"]
                    if result["status"] == "PASS" and result["candidate"]
                    else source
                )
                result["retained"] = retained
                result["retrieval"] = evaluate(retained, case)
                if result["candidate"] and result["candidate"] != source:
                    result["candidate_retrieval"] = evaluate(result["candidate"], case)
            if i < 4 and "generation" not in case:
                output = {}
                for arm in ("A", "E"):
                    row = case["arms"][arm]
                    if arm == "E" and not row["candidate"]:
                        continue
                    body = row["candidate"] if arm == "E" else source
                    context = fixed_context(body, case["peers"], i % 6)
                    answer = safe_call(
                        model, model_prompt(case["query"], context), 290, seed=9152
                    )
                    output[arm] = {
                        "response": answer,
                        "grade": grade(answer, context, case["spans"]),
                        "comparison_type": "SHADOW_UNAPPROVED_CANDIDATE"
                        if arm == "E"
                        else "ORIGINAL",
                    }
                case["generation"] = output
            write(out / "natural-runs-private-local.json", cases)
            print(f"Completed {i + 1}/{len(cases)} natural source cases", flush=True)


def summarize(cases):
    def arm_observations(arm):
        aggregate = Counter()
        for case in cases:
            row = case["arms"].get(arm)
            if row is None:
                continue
            original = case["arms"]["A"].get("retrieval", {})
            if "literal_anchor" in original and row.get("retrieval"):
                delta = int(row["retrieval"]["literal_anchor"]) - int(
                    original["literal_anchor"]
                )
                aggregate[("regressed", "tied", "improved")[delta + 1]] += 1
            if "literal_anchor" in original and row.get("candidate_retrieval"):
                delta = int(row["candidate_retrieval"]["literal_anchor"]) - int(
                    original["literal_anchor"]
                )
                aggregate[
                    ("candidate_regressed", "candidate_tied", "candidate_improved")[
                        delta + 1
                    ]
                ] += 1
            chars = (row.get("patch") or {}).get("amount", {}).get("changed")
            if chars is not None:
                aggregate["wp12_patch_characters"] += chars
            usage = row.get("model_usage") or row.get("response", {}).get("usage", {})
            for key in ("prompt_tokens", "completion_tokens"):
                if isinstance(usage.get(key), int):
                    aggregate[key] += usage[key]
        return dict(aggregate)

    return {
        "independent_natural_excerpt_families": len(cases),
        "cohorts": dict(Counter(case["group"] for case in cases)),
        "diagnostic_problem_types": dict(
            Counter(s["problem_type"] for c in cases for s in c["diagnosis"]["signals"])
        ),
        "natural_full_articles": 0,
        "human_semantic_gold": 0,
        "external_platform_calls": 0,
        "mode_by_arm": {
            "A": "ORIGINAL",
            "B": "PLAIN_MODEL",
            "C": "GENERIC_GEO_MODEL",
            "D": "FORMAL_STUDIO_SINGLE_STEP",
            "E": "ONE_RESEARCH_SEMANTIC_SLOT",
            "F": "FORMAL_DOCUMENT_LOOKAHEAD_TWO_STEPS",
        },
        "independent_factual_error_labels": None,
        "paired_retrieval_and_cost": {key: arm_observations(key) for key in ARMS},
        "arms": {
            arm: {
                "assigned": len(cases),
                "measured": sum(arm in c["arms"] for c in cases),
                "statuses": dict(
                    Counter(c["arms"][arm]["status"] for c in cases if arm in c["arms"])
                ),
                "changed_candidates": sum(
                    bool(r.get("candidate") and r["candidate"] != c["source"])
                    for c in cases
                    if (r := c["arms"].get(arm)) is not None
                ),
                "changed_retained": sum(
                    r.get("retained", c["source"]) != c["source"]
                    for c in cases
                    if (r := c["arms"].get(arm)) is not None
                ),
                "local_model_calls_known": sum(
                    r["model_calls"] or 0
                    for c in cases
                    if (r := c["arms"].get(arm)) is not None
                ),
            }
            for arm in ARMS
        },
        "generation_probe_families": sum("generation" in c for c in cases),
        "shadow_candidate_answer_families": sum(
            "E" in c.get("generation", {}) for c in cases
        ),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("dataset", type=Path)
    parser.add_argument("prior", type=Path)
    parser.add_argument("out", type=Path)
    parser.add_argument("--stage", choices=("freeze", "model", "report"), required=True)
    parser.add_argument("--aggregate", type=Path)
    args = parser.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    path = args.out / "natural-runs-private-local.json"
    if args.stage == "freeze":
        cases = freeze(args.dataset, args.prior)
        for row in cases:
            row["arms"] = {
                "A": {"status": "PASS", "candidate": row["source"], "model_calls": 0}
            }
        write(path, cases)
        studio_arms(cases)
        write(path, cases)
    else:
        cases = json.loads(path.read_text(encoding="utf8"))
    if args.stage == "model":
        model_arms(cases, args.out)
    aggregate = summarize(cases)
    write(args.out / "aggregate.json", aggregate)
    if args.aggregate:
        write(args.aggregate, aggregate)


if __name__ == "__main__":
    main()
