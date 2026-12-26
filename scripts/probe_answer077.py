"""Compare local generated source adoption on fixed and re-retrieved contexts."""

import argparse
import json
from hashlib import sha256
from pathlib import Path
from threading import Event
from time import monotonic

from geo.application.hybrid_retrieval import TOKENIZER_VERSION, tokenize
from geo.build_verify import verify
from geo.experiments.fixed_sources import Candidate, position_plan
from geo.experiments.local_pilot_retrieval import rank
from geo.experiments.paired_retrieval075 import comparison_pools
from geo.studio import models8
from geo.verification.evidence_alignment import lexical_form, propositions

VERSION = "geo-local-answer-source-probe-v1"
OWNER = "云岚图书馆"
QUERY = OWNER + "借阅需要出示什么证件？"
REQUIRED = OWNER + "借阅需要出示有效读者证。"
FILL = "材料归还时须保持完好。" + "阅览区设有咨询台和资料架。" * 10
BASE = REQUIRED + FILL
REFLOW = REQUIRED + "\n" + FILL
PEERS = {
    "neighbor": "青屿图书馆借阅需要出示预约凭证。请提前核对证件。",
    "directory": "图书阅览区有值班人员。图书馆开闭馆以通知为准。",
}
BUDGET = 120
LIMIT = 5


def digest(value):
    return sha256(value.encode()).hexdigest()


def prompt(sources):
    return (
        "按材料回答，只有来源明确写出的完整原句才能作为答案。"
        '每项提供原句和从 1 开始的来源序号。材料不足时返回 {"claims":[]}。'
        'JSON 格式为 {"claims":[{"quote":"原句","source":1}]}。不要输出其他文字。'
        "\n"
        + json.dumps(
            {
                "query": QUERY,
                "sources": [
                    {"id": i, "text": text} for i, (_, text) in enumerate(sources, 1)
                ],
            },
            ensure_ascii=False,
        )
    )


def score(text, sources):
    try:
        parsed = json.loads(text) if text else None
    except json.JSONDecodeError:
        parsed = None
    if (
        not isinstance(parsed, dict)
        or set(parsed) != {"claims"}
        or not isinstance(parsed["claims"], list)
        or len(parsed["claims"]) > 5
        or any(
            not isinstance(c, dict)
            or set(c) != {"quote", "source"}
            or not isinstance(c["quote"], str)
            or not c["quote"].strip()
            or type(c["source"]) is not int
            for c in parsed["claims"]
        )
    ):
        return {"status": "UNOBSERVED", "supported_target_adoption": None}
    target_support = set()
    invalid, unsupported, correct_owner = 0, 0, False
    for claim in parsed["claims"]:
        number = claim["source"]
        if not 1 <= number <= len(sources):
            invalid += 1
            continue
        source_id, body = sources[number - 1]
        fact = lexical_form(claim["quote"])
        if fact not in {lexical_form(s) for s in propositions(body)}:
            unsupported += 1
            continue
        if source_id.startswith("target"):
            target_support.add(fact)
            correct_owner |= OWNER in claim["quote"]
    return {
        "status": "OBSERVED",
        "claims": len(parsed["claims"]),
        "invalid_citations": invalid,
        "unsupported_citations": unsupported,
        "target_cited": any(
            1 <= c["source"] <= len(sources)
            and sources[c["source"] - 1][0].startswith("target")
            for c in parsed["claims"]
        ),
        "supported_target_adoption": lexical_form(REQUIRED) in target_support,
        "supported_target_owner_mentioned": correct_owner,
    }


def contexts():
    for branch, article in (("original", BASE), ("candidate", REFLOW)):
        articles = {"target": article, **PEERS}
        fixed = [
            Candidate(
                family_id=key,
                version_id=key + "-" + (branch if key == "target" else "fixed"),
                url=f"https://{key}.example.invalid/article",
                body=value,
            )
            for key, value in articles.items()
        ]
        for row in position_plan(QUERY, fixed, "target", count=len(fixed)):
            if row["schedule"] == "latin":
                yield (
                    "fixed",
                    branch,
                    row["repeat_index"],
                    [(s["family_id"], s["body"]) for s in row["prompt"]["sources"]],
                )
    for branch, pool in zip(
        ("original", "candidate"), comparison_pools(BASE, REFLOW, PEERS), strict=True
    ):
        sources, used = [], 0
        for row in rank(QUERY, pool, None)["bm25"][:LIMIT]:
            key = row["key"]
            size = len(tokenize(pool[key]))
            if used + size > BUDGET:
                break
            used += size
            sources.append((key, pool[key]))
        yield "reretrieved", branch, 0, sources


def measure():
    assert BASE != REFLOW and verify(BASE, REFLOW)["status"] == "PASS"
    manifest = list(contexts())
    prompts = [prompt(sources) for _, _, _, sources in manifest]
    rows, runtime = models8._language_batch(
        [("llm", question, "") for question in prompts],
        monotonic() + 130,
        Event(),
        isolate_errors=True,
    )
    results = []
    for (mode, branch, repeat, sources), submitted, row in zip(
        manifest, prompts, rows, strict=True
    ):
        answer = row["value"]
        results.append(
            {
                "mode": mode,
                "branch": branch,
                "repeat": repeat,
                "prompt_sha256": digest(submitted),
                "source_order": [
                    {"id": key, "sha256": digest(body)} for key, body in sources
                ],
                "result": score(answer, sources),
                "answer": answer,
                "response_error": row["error"],
                "usage": row["usage"],
                "latency_ms": row["ms"],
            }
        )
    return {
        "version": VERSION,
        "measured_scope": "LOCAL_MODEL_SYNTHETIC",
        "tokenizer": TOKENIZER_VERSION,
        "retrieved_budget": BUDGET,
        "retriever": "BM25",
        "safety": "PASS",
        "runtime": runtime,
        "experiments": results,
        "actual_cost": None,
        "observed_platform": None,
        "causal_gain": None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = measure()
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(result, file, ensure_ascii=False, indent=2)
    print(
        [
            (
                row["mode"],
                row["branch"],
                row["repeat"],
                row["result"]["supported_target_adoption"],
            )
            for row in result["experiments"]
        ]
    )


if __name__ == "__main__":
    main()
