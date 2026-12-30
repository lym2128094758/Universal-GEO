"""Offline blind review. The caller supplies independently frozen sources and question."""

import argparse
import json
from pathlib import Path

from geo.experiments.citation_attribution import (
    Chain,
    QuestionRecord,
    ballot,
    evaluate_endpoints,
    reconcile,
    validate,
)
from scripts.geo001_recount import read


def review(chain_file, question_file, source_file, anonymous_id, votes=None):
    chain = Chain.model_validate_json(chain_file.read_bytes())
    freeze = QuestionRecord.model_validate_json(question_file.read_bytes())
    sources = read(source_file)
    validate(chain, sources, freeze)
    if votes is None:
        return ballot(chain, anonymous_id)
    return {
        "judgments": reconcile(chain, anonymous_id, read(votes)),
        "structured": evaluate_endpoints(chain, sources, freeze),
    }


if __name__ == "__main__":
    p = argparse.ArgumentParser(description=__doc__)
    for arg in ("chain", "question", "sources"):
        p.add_argument(arg, type=Path)
    p.add_argument("anonymous_id")
    p.add_argument("--votes", type=Path)
    args = p.parse_args()
    print(
        json.dumps(
            review(
                args.chain, args.question, args.sources, args.anonymous_id, args.votes
            ),
            ensure_ascii=False,
            indent=2,
        )
    )
