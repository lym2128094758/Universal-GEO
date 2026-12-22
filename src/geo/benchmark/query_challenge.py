"""Pre-authored synthetic Chinese relevance cases, independent of retrieval output."""

import json
from hashlib import sha256

from geo.benchmark.longform import ROOT

CHALLENGE = ROOT / "query_challenge_zh_v1.txt"


def challenge() -> tuple[dict, list[dict]]:
    entries = []
    lines = CHALLENGE.read_text(encoding="utf-8-sig").splitlines()
    for n, line in enumerate((x for x in lines if x and not x.startswith("#")), 1):
        sector, entity, topic, *paragraphs, queries = line.split("|")
        if len(paragraphs) != 5:
            raise ValueError("Every family needs five fixed competing sources.")
        family = f"SEM-{n:02}"
        data = [
            {"id": str(i), "text": text, "family_id": f"{family}-{i}"}
            for i, text in enumerate(paragraphs, 1)
        ]
        for code, item in enumerate(queries.split(";"), 1):
            category, query, answer = item.split(":")
            evidence = {k: 2 for k in answer if k not in {"0", "?"}}
            own_evidence = any(k in evidence for k in "123")
            topical = category not in {"干扰", "指代"} and answer != "?"
            topic_grades = {"A": 2 if own_evidence else 1} if topical else {}
            if "4" in evidence:
                topic_grades["B"] = 2
            if category == "同名" and "4" not in evidence:
                topic_grades["B"] = 1
            if answer == "?":
                support = "UNKNOWN"
            elif category == "干扰":
                support = "KEYWORD_DISTRACTOR"
            elif category == "外部" or answer == "0" and category == "同名":
                support = "EXTERNAL_FACT_REQUIRED"
            elif answer.startswith("0"):
                support = "PARTIAL_SUPPORT"
            else:
                support = "SUPPORTED"
            entries.append(
                {
                    "case_id": f"{family}-{code:02}",
                    "article_family": family,
                    "template_family": f"authored-scenario-{family}",
                    "split": "development" if n % 3 == 1 else "holdout",
                    "industry": sector,
                    "entity": entity,
                    "topic": topic,
                    "category": category,
                    "query": query,
                    "sources": data,
                    "paragraph_grades": evidence,
                    "article_grades": topic_grades,
                    "topic_relevant_to_target": topical if answer != "?" else None,
                    "entity_relevant_to_target": (
                        category not in {"同名", "干扰"} if answer != "?" else None
                    ),
                    "support": support,
                    "annotation_source": "PREAUTHORED_SYNTHETIC_LABEL_NOT_INDEPENDENTLY_REVIEWED",
                    "evidence": [row for row in data if row["id"] in evidence],
                }
            )
    payload = json.dumps(entries, ensure_ascii=False, sort_keys=True).encode()
    return {
        "version": "geo-sem-zh-v1",
        "sha256": sha256(payload).hexdigest(),
        "size": len(entries),
        "split": "by article family and authoring scenario",
    }, entries
