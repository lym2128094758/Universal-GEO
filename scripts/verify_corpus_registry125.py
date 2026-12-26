"""Validate real-source corpus isolation against the frozen benchmark registry."""

import argparse
import json
from collections import Counter
from hashlib import sha256
from pathlib import Path

from scripts.run_pipeline099 import write

REGISTRY = (
    Path(__file__).resolve().parents[1] / "research/corpus/dataset-registry125.json"
)


def jsonl(path):
    with path.open(encoding="utf8") as handle:
        for line in handle:
            if line.strip():
                yield json.loads(line)


def unique(records):
    items = {}
    for row in records:
        if row["id"] in items:
            raise ValueError("duplicate source identifier")
        items[row["id"]] = row
    return items


def validate(corpus, log_queries, datasets, benchmarks):
    docs = unique(jsonl(corpus / "documents.jsonl"))
    queries = unique(jsonl(corpus / "queries.jsonl"))
    logs = unique(jsonl(log_queries))
    families = {}
    hashes = {}
    domains = Counter()
    publication_dates = 0
    judgment_count = 0
    for row in docs.values():
        dataset = datasets[row["dataset"]]
        if "document" not in dataset["roles"]:
            raise ValueError("dataset cannot provide documents")
        digest = sha256(row["text"].encode()).hexdigest()
        if row["sha256"] != digest:
            raise ValueError("source text fingerprint mismatch")
        split = row["group_split"]
        if not row["family"] or split not in {"dev", "test"}:
            raise ValueError("missing actual experiment split")
        if families.setdefault(row["family"], split) != split:
            raise ValueError("near-duplicate family crossed the split")
        if hashes.setdefault(digest, split) != split:
            raise ValueError("exact document bytes crossed the split")
        domain = row["source_domain"]
        domains[domain or "UNOBSERVED"] += 1
        publication_dates += row["article_publication_date"] is not None
    for row in jsonl(corpus / "qrels.jsonl"):
        doc = docs[row["document_id"]]
        query = queries[row["query_id"]]
        if (
            doc["dataset"] != query["dataset"]
            or "judgment" not in datasets[doc["dataset"]]["roles"]
        ):
            raise ValueError(
                "unlicensed cross-source gold or incompatible judgment type"
            )
        judgment_count += 1
    for q in queries.values():
        if "query" not in datasets[q["dataset"]]["roles"]:
            raise ValueError("dataset cannot provide queries")
        for doc_id in q["positive_document_ids"] + q["judged_competitor_ids"]:
            if (
                docs[doc_id]["group_split"] != q["group_split"]
                or q["group_split"] is None
            ):
                raise ValueError(
                    "a selected positive or hard negative crossed its query split"
                )
    if set(logs) & queries.keys() or any(
        row["document_id"] is not None or row["qrel"] is not None or not row["answers"]
        for row in logs.values()
    ):
        raise ValueError(
            "closed-book logs acquired unverified document labels or duplicate IDs"
        )
    for run in benchmarks.values():
        required = set(run["required_roles"])
        for dataset in run["datasets"]:
            if not required <= set(datasets[dataset]["roles"]):
                raise ValueError(
                    f"{dataset} cannot support assigned benchmark {run['purpose']}"
                )
    return {
        "work_package": "BUILD-125",
        "datasets": len(datasets),
        "benchmarks": len(benchmarks),
        "documents": len(docs),
        "questions_claims": len(queries),
        "judgments": judgment_count,
        "logged_queries_independent": len(logs),
        "families": len(families),
        "family_distribution": dict(Counter(families.values())),
        "known_document_domains": dict(domains),
        "verified_publication_dates": publication_dates,
        "complete_time_separation": False,
        "complete_domain_separation": False,
        "raw_sources_redistributed": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("log_queries", type=Path)
    parser.add_argument("receipt", type=Path)
    options = parser.parse_args()
    registry = json.loads(REGISTRY.read_text(encoding="utf8"))
    write(
        options.receipt,
        validate(
            options.corpus,
            options.log_queries,
            registry["datasets"],
            registry["benchmarks"],
        ),
    )


if __name__ == "__main__":
    main()
