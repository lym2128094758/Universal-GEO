"""Measure existing conclusion moves and new extractive location FAQ eligibility."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from geo.build_strategy.engine import CONCLUSION, preview, rollback
from geo.build_verify import verify
from geo.generation.source_qa import local_location_qa
from geo.studio.article import parse_snapshot
from scripts.geo_research_runner import store

DIRECT_LOCATION = re.compile(
    r"(?P<owner>[一-鿿A-Za-z0-9-]{2,32}?)(?:位于|的地点为)[一-鿿A-Za-z0-9-]{2,32}。"
)


def source_questions(article):
    questions = set()
    for block in parse_snapshot(article, "markdown").blocks:
        if block.block_type != "PARAGRAPH" or block.source_start is None:
            continue
        text = article[block.source_start : block.source_end]
        source = DIRECT_LOCATION.fullmatch(text)
        if source:
            questions.add(source["owner"] + "在哪里？")
    return sorted(questions)


def assess_move(article, frozen=()):
    if not CONCLUSION.search(article):
        return "NO_EXPLICIT_CONCLUSION"
    result = preview(article, frozen=list(frozen))
    if not result["changed"]:
        return result["reason"]
    details = result["details"]
    if rollback(article, result["text"], result) != article:
        raise ValueError("conclusion executor lost its binding patches")
    patches = [
        {"start": a, "end": b, "before": article[a:b], "after": replacement}
        for a, b, replacement in details["edits"]
    ]
    return verify(
        article,
        result["text"],
        patches=patches,
        source_sha256=details["source_sha256"],
        frozen=frozen,
    )["status"]


def evaluate(rows):
    qa = Counter()
    move = Counter()
    eligible = 0
    for item in rows:
        original = item["research_text"]
        move[assess_move(original)] += 1
        questions = source_questions(original)
        if not questions:
            qa["NO_EXPLICIT_PARAGRAPH_LOCATION_QUESTION"] += 1
            continue
        eligible += 1
        for query in questions:
            result = local_location_qa(original, "markdown", query)
            qa[result["status"]] += 1
    return {
        "natural_complete_source_families": len(rows),
        "eligible_natural_question_families_before_wp13": eligible,
        "natural_clause_and_paragraph_qa": dict(qa),
        "natural_existing_conclusion_move": dict(move),
        "source_derived_location_questions_only": True,
        "registered_qa_execution_route_added": False,
        "formal_saves": 0,
        "platform_effect": None,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("aggregate", type=Path)
    args = parser.parse_args()
    docs = json.loads(args.corpus.read_text(encoding="utf8"))
    result = evaluate(docs)
    store(args.aggregate, result)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
