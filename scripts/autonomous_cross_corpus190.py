"""Compare true local competition windows over natural complete source snapshots."""

import argparse
import json
from collections import Counter, defaultdict
from pathlib import Path
from threading import Event
from time import monotonic

from geo.build_strategy import fingerprint
from geo.experiments.local_pilot_retrieval import rank
from geo.studio import models8
from scripts.evaluate_competition141 import safe_call
from scripts.evaluate_real119 import shown
from scripts.geo_research_runner import store
from scripts.run_competition139 import chunks, fixed_context, grade, model_prompt, terms
from scripts.run_local_patch118 import read_jsonl

BUDGETS = (120, 256, 512, 1024, 2048)
SCALES = (3, 5, 10, 20)


def jobs(corpus, partitions, competing):
    docs = {
        r["family"]: r
        for r in json.loads(
            (corpus / "natural-corpus-private-local.json").read_text(encoding="utf8")
        )
    }
    old_peers = read_jsonl(competing / "excerpt-competitors.jsonl")
    peers = [r for r in old_peers if r["evaluation_split"] == "held_out"]
    all_queries = json.loads(
        (partitions / "original-only-annotations-private-local.json").read_text(
            encoding="utf8"
        )
    )
    found = []
    seen_topics = set()
    known = [(d, terms(d["text"])) for d in peers]
    for query in sorted(
        all_queries, key=lambda r: fingerprint(r["family"] + "/" + r["text"])
    ):
        if query["split"] != "held_out":
            continue
        candidate = docs[query["family"]]
        topic = candidate["sector"]
        if topic in seen_topics:
            continue
        search_terms = terms(query["text"])
        rivals = sorted(
            known, key=lambda d: (-len(search_terms & d[1]), fingerprint(d[0]["id"]))
        )
        original = candidate["research_text"]
        a, b = query["answer_scope"]
        if not 40 <= b - a <= 500:
            continue
        anchor = original[a:b]
        # Use a single exact sentence as a conservative answer anchor.
        part = anchor.split("。", 1)[0].strip()
        if not 16 <= len(part) <= 100:
            continue
        relevant = [p["text"] for p, _ in rivals if p["title"] != candidate["title"]]
        if len(relevant) < max(SCALES):
            continue
        found.append(
            {
                "sector": topic,
                "family": query["family"],
                "query": query["text"],
                "original": original,
                "answer_literal": part,
                "prefix_gold_span": [a, b],
                "peers": relevant[: max(SCALES)],
            }
        )
        seen_topics.add(topic)
    return found


def ranked(prose, rivals, question, budget):
    collection = {
        f"{i}/{j}": segment
        for i, text in enumerate([prose, *rivals])
        for j, segment in enumerate(chunks(text, maximum=450))
    }
    ordering = rank(question, collection, None)["bm25"]
    keys = [v["key"] for v in ordering[: max(8, budget // 100)]]
    packed, used = shown(collection, keys, budget)
    context = [
        {
            "alias": f"S{i:02}",
            "role": "target" if key.startswith("0/") else "peer",
            "text": text,
            "chunk": key,
        }
        for i, (key, text) in enumerate(packed, 1)
    ]
    return context, used


def retrieval(panel):
    rows = []
    for case in panel:
        for n in SCALES:
            for budget in BUDGETS:
                rivals = case["peers"][:n]
                ctx, cost = ranked(case["original"], rivals, case["query"], budget)
                rows.append(
                    {
                        "family": case["family"],
                        "sector": case["sector"],
                        "competition_size": n,
                        "tokens": budget,
                        "actual_tokens": cost,
                        "mechanism": "BM25_CHUNK_AND_PACK",
                        "on_target_visible": any(
                            part["role"] == "target" for part in ctx
                        ),
                        "literal_anchor": any(
                            part["role"] == "target"
                            and case["answer_literal"] in part["text"]
                            for part in ctx
                        ),
                        "context": ctx,
                    }
                )
    return rows


def assigned_protocols(panel):
    cases = {}
    for index, entry in enumerate(panel):
        body = entry["original"]
        base = entry["peers"][:5]
        fixed = fixed_context(body, base, index % 6)
        indexed, _ = ranked(body, base, entry["query"], 512)
        deleted = [p for p in fixed if p["role"] != "target"]
        for protocol, view in (
            ("FIXED", fixed),
            ("REINDEXED", indexed),
            ("ALIASES_PRESERVED_REMOVAL", deleted),
        ):
            key = entry["family"] + "/" + protocol
            if key in cases:
                raise ValueError("duplicate family/protocol assignment")
            prompt = model_prompt(entry["query"], view)
            anchor = entry["answer_literal"]
            binding = fingerprint(
                json.dumps(
                    [key, entry["sector"], prompt, anchor, 240, 9190],
                    ensure_ascii=False,
                    separators=(",", ":"),
                )
            )
            cases[key] = (entry, protocol, view, prompt, anchor, binding)
    return cases


def reconcile_generation_cache(cases, completed):
    for key, record in completed.items():
        if key not in cases:
            raise ValueError("generation checkpoint contains an unassigned case")
        entry, protocol, view, _, anchor, binding = cases[key]
        if (
            record["family"] != entry["family"]
            or record["sector"] != entry["sector"]
            or record["protocol"] != protocol
            or record["context"] != view
            or record["assignment_sha256"] != binding
            or record["grade"] != grade(record["raw_model"], view, [anchor])
        ):
            raise ValueError(
                "generation checkpoint does not match the frozen assignment"
            )
    versions = {record["backend"]["version"] for record in completed.values()}
    if not all(versions) or len(versions) > 1:
        raise ValueError("generation checkpoint mixes backend model versions")
    return versions


def gen(panel, out):
    path = out / "generations-private-local.json"
    completed = json.loads(path.read_text(encoding="utf8")) if path.exists() else {}
    cases = assigned_protocols(panel)
    versions = reconcile_generation_cache(cases, completed)
    if len(completed) == len(cases):
        return completed
    with models8._local_chat_session(
        monotonic() + 1200, Event(), context_size=4096
    ) as (client, backend):
        if versions and versions != {backend["version"]}:
            raise ValueError(
                "generation backend changed; use a separate output directory"
            )
        for key, (entry, protocol, view, prompt, anchor, binding) in cases.items():
            if key in completed:
                continue
            result = safe_call(client, prompt, 240, seed=9190)
            completed[key] = {
                "family": entry["family"],
                "sector": entry["sector"],
                "protocol": protocol,
                "assignment_sha256": binding,
                "context": view,
                "raw_model": result,
                "backend": backend,
                "grade": grade(result, view, [anchor]),
            }
            store(path, completed)
            print(len(completed), protocol, flush=True)
    return completed


def measure(rows):
    scopes = defaultdict(list)
    for row in rows:
        scopes[(row["competition_size"], row["tokens"])].append(row)
    return {
        f"{size}/{budget}": {
            "families": len(data),
            "visible": sum(r["on_target_visible"] for r in data),
            "literal_anchor": sum(r["literal_anchor"] for r in data),
        }
        for (size, budget), data in sorted(scopes.items())
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("corpus", type=Path)
    p.add_argument("partitions", type=Path)
    p.add_argument("competition", type=Path)
    p.add_argument("out", type=Path)
    p.add_argument("--mode", choices=("retrieval", "generate"), required=True)
    p.add_argument("--aggregate", type=Path)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    panel = jobs(args.corpus, args.partitions, args.competition)
    r = gen(panel, args.out) if args.mode == "generate" else {}
    store(args.out / "design-private-local.json", panel)
    parsed = retrieval(panel)
    store(args.out / "context-observations-private-local.json", parsed)
    codes = Counter(
        f"{g['protocol']}/" + ("PARSE_OK" if g["grade"]["parse_ok"] else "MISSING")
        for g in r.values()
    )
    report = {
        "source_families": len(panel),
        "topics": sorted({p["sector"] for p in panel}),
        "measured_bm25": measure(parsed),
        "local_generation_count": len(r),
        "local_parse_by_protocol": dict(codes),
        "literal_evidence_matches": dict(
            Counter(
                g["protocol"]
                for g in r.values()
                if g["grade"].get("effective_target_literal")
            )
        ),
        "no_op_source_only": True,
        "comparison_other_retrievers": None,
        "human_semantic_support": None,
        "report_scope": "original-only mixed wiki articles and real excerpts; operating intent still needs labels",
    }
    store(args.out / "aggregate.json", report)
    if args.aggregate:
        store(args.aggregate, report)
    print(
        json.dumps(
            {
                "families": len(panel),
                "retrieval_rows": len(parsed),
                "local_generations": len(r),
            }
        )
    )


if __name__ == "__main__":
    main()
