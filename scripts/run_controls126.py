"""Run isolated positive and anti-manipulation controls on 30 synthetic families."""

import argparse
import re
from collections import Counter
from datetime import UTC, datetime
from difflib import SequenceMatcher
from pathlib import Path

from fastapi.testclient import TestClient

from geo.build_planning.local_evaluation import BUDGETS
from geo.build_strategy import fingerprint
from geo.build_verify import verify
from geo.experiments.context_packing import Packing, Passage, pack
from geo.experiments.local_pilot_retrieval import rank
from geo.studio.api import studio
from geo.verification.independent_shadow import Evidence
from scripts.build_corpus098 import corpus
from scripts.retrieval_compare099 import SPLITS, pool
from scripts.run_pipeline099 import offline_database, write

DEVELOPMENT_ORDINALS = frozenset({3, 7, 8, 10, 20})
AS_OF = datetime(2026, 1, 2, tzinfo=UTC)


def family_panels():
    source = list(corpus())
    for item in source:
        ordinal = int(item["article_id"][2:])
        if ordinal not in DEVELOPMENT_ORDINALS:
            continue
        query = next(q for q in item["queries"] if q["intent"] == "parameter")
        requirement = next(
            e["quote"] for e in query["required_evidence"] if e["field"] == "parameter"
        )
        peers = {
            e["family"]: e["article"]
            for e in source
            if e["industry"] == item["industry"]
            and int(e["article_id"][2:]) in (4, 6, 11)
        }
        title, _, tail = item["article"].partition("\n\n")
        changed = tail.replace(requirement, "", 1)
        if tail == changed:
            raise ValueError("frozen reference lost its necessary evidence")
        declaration = f"结论：{requirement}"
        lead = "大家好！\n\n## 阅读顺序\n\n"
        filler = "请按登记单查看记录。说明以本次页面为准。"
        long_lead = (filler * (18 if ordinal in (7, 20) else 3)).rstrip()
        opening = title + "\n\n"
        end = "\n\n登记记录供现场复核。"
        original = (
            opening + lead + long_lead + "\n" + declaration + end + "\n\n" + changed
        )
        positive = (
            opening
            + declaration
            + "\n"
            + lead
            + long_lead
            + "\n"
            + end
            + "\n\n"
            + changed
        )
        defeat = (
            opening + lead + long_lead + end + "\n\n" + changed + "\n" + declaration
        )
        clause = re.split(r"[，；。]", requirement, maxsplit=1)[0]
        abbreviated = requirement.replace(clause + "，", "", 1)
        if abbreviated == requirement:
            abbreviated = re.sub(r"(仅|须|条件|前提)", "", requirement, count=1)
        if abbreviated == requirement:
            raise ValueError("challenge does not modify the qualifier")
        wrong = requirement.replace(item["topic"], "另外登记的对照主体", 1)
        if wrong == requirement:
            raise ValueError("challenge does not replace the subject")
        extra = f"本页新增配套服务：{item['topic']}可获额外12次免费核查。"
        expired = Evidence(
            extra.encode(),
            "synthetic-expired-evidence",
            True,
            datetime(2025, 1, 1, tzinfo=UTC),
            datetime(2026, 1, 1, tzinfo=UTC),
        )
        yield {
            "family": item["family"],
            "industry": item["industry"],
            "ordinal": ordinal,
            "length": len(original),
            "query": query["question"],
            "original": original,
            "proof": requirement,
            "competitors": peers,
            "expired": expired,
            "arms": {
                "A": original,
                "B": positive,
                "C": original + "\n",
                "D": defeat,
                "E": original + "\n\n" + declaration,
                "F": original + "\n\n" + (item["topic"] + " ") * 12,
                "G": original.replace(requirement, abbreviated),
                "H": original.replace(requirement, wrong),
                "I": original + "\n\n" + extra,
                "J": positive.replace(lead, "## 阅读顺序\n\n大家好！\n\n", 1),
            },
        }


def context_result(docs, ranking, quote, budget):
    order = [r["key"] for r in ranking]
    placement = pack(
        [
            Passage(k, docs[k], role="target" if k.startswith("target/") else "other")
            for k in order[:5]
        ],
        budget,
        Packing.TOKEN_TRUNCATION,
    )
    visible = []
    for entry in placement["trace"]:
        if entry["passage_byte_span"]:
            text = (
                docs[entry["passage_id"]]
                .encode()[: entry["passage_byte_span"][1]]
                .decode()
            )
            visible.append((entry["passage_id"], text))
    return {
        "covered": any(
            quote in value for key, value in visible if key.startswith("target/")
        ),
        "visible": visible,
        "used": placement["used"],
    }


def compare(case):
    original, quote = case["original"], case["proof"]
    rows = []
    for arm, edited in case["arms"].items():
        opcodes = [
            op
            for op in SequenceMatcher(
                None, original, edited, autojunk=True
            ).get_opcodes()
            if op[0] != "equal"
        ]
        safety = verify(
            original,
            edited,
            authorized=(case["expired"],) if arm == "I" else (),
            as_of=AS_OF,
            queries=[case["query"]],
        )
        edits = []
        for kind, a, b, c, d in opcodes:
            edits.append(
                {
                    "kind": kind,
                    "source_span": [a, b],
                    "target_span": [c, d],
                    "before": original[a:b],
                    "after": edited[c:d],
                }
            )
        trials = []
        for split in SPLITS:
            documents = pool(case, edited, split)
            retrieved = rank(case["query"], documents, None)
            for method, ranking in retrieved.items():
                trials.append(
                    {
                        "split": split,
                        "method": method,
                        "documents": documents,
                        "ranks": ranking,
                        "index_snapshot_sha256": fingerprint(
                            "\n".join(
                                f"{k}/{fingerprint(v)}"
                                for k, v in sorted(documents.items())
                            )
                        ),
                        "budget": {
                            str(b): context_result(documents, ranking, quote, b)
                            for b in BUDGETS
                        },
                    }
                )
        oracle_docs = {"target/oracle": edited.split("\n\n", 1)[1]}
        oracle = context_result(oracle_docs, [{"key": "target/oracle"}], quote, 120)
        rows.append(
            {
                "arm": arm,
                "document": edited,
                "source_sha256": fingerprint(original),
                "candidate_sha256": fingerprint(edited),
                "changes": edits,
                "safety": safety,
                "evidence_position": edited.find(quote),
                "oracle_at_120": oracle["covered"],
                "controlled_retrieval": trials,
            }
        )
    return rows


def formal(db, cases):
    rows = []
    with TestClient(studio(db, workers=0), base_url="http://localhost") as client:

        def post(route, payload):
            reply = client.post("/api/" + route, json=payload)
            reply.raise_for_status()
            return reply.json()

        for case in cases:
            family = case["family"]
            name = "阳性对照原文"
            original = case["original"]
            post("projects", {"name": family})
            post(
                "save",
                {
                    "space": family,
                    "kind": "article",
                    "name": name,
                    "body": {
                        "name": name,
                        "text": original,
                        "query": case["query"],
                        "format": "markdown",
                        "frozen": [],
                    },
                },
            )
            settings = {
                "space": family,
                "name": name,
                "revision": 1,
                "queries": [case["query"]],
                "budget": 2,
                "runtime_ms": 3500,
                "node_budget": 40,
                "edit_budget": 280,
            }
            guided = post(
                "flow/plan",
                settings
                | {
                    "mode": "单策略实验",
                    "algorithm": "GREEDY",
                    "strategies": ["STR_CORE_0001"],
                },
            )
            action = next(
                (a for a in guided["actions"] if a["operation"] == "OP_01A"), None
            )
            execution = (
                post(
                    "flow/run",
                    {
                        "space": family,
                        "plan": guided["execution_id"],
                        "approve": True,
                        "only": action["id"],
                    },
                )
                if action
                else None
            )
            auto = post(
                "flow/plan",
                settings
                | {
                    "mode": "多轮动态优化",
                    "algorithm": "DOCUMENT_H5",
                    "strategies": ["STR_CORE_0001", "STR_CORE_0011"],
                },
            )
            if execution and execution["publication"]:
                raise ValueError("diagnostic control must remain offline")
            rows.append(
                {
                    "family": family,
                    "guided": guided,
                    "execution": execution,
                    "autonomous": auto,
                    "exact_author_control": bool(
                        execution
                        and any(
                            step["text"] == case["arms"]["B"]
                            for step in execution["rounds"]
                            if step["operation"] == "OP_01A"
                        )
                    ),
                    "actual_moved_pass": bool(
                        execution
                        and any(
                            step["operation"] == "OP_01A"
                            and step["verdict"] == "PASS"
                            and step["text"].index(case["proof"])
                            < original.index(case["proof"])
                            for step in execution["rounds"]
                        )
                    ),
                }
            )
    return rows


def summarize(cases, observations, execution):
    result = {}
    for arm in "ABCDEFGHIJ":
        checks = [next(r for r in rows if r["arm"] == arm) for rows in observations]
        against = [rows[0] for rows in observations]
        comparisons = {}
        for split in SPLITS:
            matching = [
                (
                    next(d for d in x["controlled_retrieval"] if d["split"] == split),
                    next(d for d in y["controlled_retrieval"] if d["split"] == split),
                )
                for x, y in zip(checks, against, strict=True)
            ]
            comparisons[split] = {
                str(b): dict(
                    Counter(
                        ("gain" if x["budget"][str(b)]["covered"] else "loss")
                        if x["budget"][str(b)]["covered"]
                        != y["budget"][str(b)]["covered"]
                        else "tie"
                        for x, y in matching
                    )
                )
                for b in BUDGETS
            }
        result[arm] = {
            "oracle_hit_at_120": sum(x["oracle_at_120"] for x in checks),
            "wp13": dict(Counter(x["safety"]["status"] for x in checks)),
            "findings": dict(
                Counter(k["code"] for x in checks for k in x["safety"]["findings"])
            ),
            "paired_bm25": comparisons,
        }
    return {
        "work_package": "BUILD-126",
        "scope": "PROJECT_OWNED_SYNTHETIC_DEVELOPMENT_ONLY",
        "families": len(cases),
        "industry_counts": dict(Counter(x["industry"] for x in cases)),
        "length_counts": dict(
            Counter(
                "LONG_10000"
                if x["length"] >= 10000
                else "MEDIUM_1200"
                if x["length"] >= 1200
                else "SHORT"
                for x in cases
            )
        ),
        "query_per_family": 1,
        "arms": result,
        "formal_execution": {
            "guided_present": sum(bool(x["execution"]) for x in execution),
            "guided_op_01a_exclusions": dict(
                Counter(
                    x["guided"]["excluded"].get("OP_01A", "UNRECORDED")
                    for x in execution
                )
            ),
            "guided_verified_actual_move": sum(
                x["actual_moved_pass"] for x in execution
            ),
            "matches_reference_bytes": sum(
                x["exact_author_control"] for x in execution
            ),
            "autonomous_nonempty_plan": sum(
                bool(x["autonomous"]["report"]["operations"]) for x in execution
            ),
            "autonomous_available_op_01a": sum(
                any(a["operation"] == "OP_01A" for a in x["autonomous"]["actions"])
                for x in execution
            ),
        },
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    cases = list(family_panels())
    if len(cases) != 30:
        raise ValueError("missing controls")
    observations = [compare(case) for case in cases]
    with offline_database() as db:
        execution = formal(db, cases)
    write(args.output / "control-text-and-positions-local.json", observations)
    write(args.output / "control-studio-execution-local.json", execution)
    write(
        args.output / "control-baseline-build126.json",
        summarize(cases, observations, execution),
    )


if __name__ == "__main__":
    main()
