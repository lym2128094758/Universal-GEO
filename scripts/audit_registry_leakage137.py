"""Validate current corpus roles and measure cross-source and development leakage."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

from scripts.import_real117 import normalized
from scripts.run_pipeline099 import write
from scripts.verify_corpus_registry125 import jsonl

ROOT = Path(__file__).resolve().parents[1]
MANIFEST = ROOT / "research/corpus/dataset-benchmark-registry.json"


def load_registry(path=MANIFEST):
    delta = json.loads(path.read_text(encoding="utf8"))
    source = (ROOT / delta["base_registry"]).resolve()
    if not source.is_relative_to(ROOT):
        raise ValueError("unsafe base registry location")
    base = json.loads(source.read_text(encoding="utf8"))
    if (base["datasets"].keys() & delta["datasets"].keys()) or (
        base["benchmarks"].keys() & delta["benchmarks"].keys()
    ):
        raise ValueError(
            "registry revisions cannot silently shadow named datasets or benchmarks"
        )
    datasets = base["datasets"] | delta["datasets"]
    benchmarks = base["benchmarks"] | delta["benchmarks"]
    for name, benchmark in benchmarks.items():
        scores = set(benchmark["required_roles"])
        if any(not scores <= set(datasets[d]["roles"]) for d in benchmark["datasets"]):
            raise ValueError(f"unavailable observed roles for {name}")
    return datasets, benchmarks


def hashes(query):
    return sha256(normalized(query).encode()).hexdigest()


def inspect(corpus, chinese, fit, mdn, locked):
    development = {r["family"] for r in fit["development"]}
    frozen = {r["family"] for r in fit["test"]}
    if frozen != {r["family"] for r in locked} or development & frozen:
        raise ValueError(
            "effect calibration used a shared or substituted article family"
        )
    registry = {
        r["family"]: r["group_split"] for r in jsonl(corpus / "documents.jsonl")
    }
    if any(registry.get(r) != "dev" for r in development) or any(
        registry.get(r) != "test" for r in frozen
    ):
        raise ValueError("effect calibration did not respect the corpus group split")
    model_chinese = {hashes(r["query"]) for r in locked}
    official_chinese = {hashes(r["query"]) for r in jsonl(chinese)}
    ordinary_corpus = {hashes(r["query"]) for r in jsonl(corpus / "queries.jsonl")}
    mdn_articles = {r["local_article_sha256"] for r in mdn["provenance"]}
    alternative_articles = {r["sha256"] for r in jsonl(corpus / "documents.jsonl")}
    return {
        "work_package": "BUILD-137",
        "development_family_count": len(development),
        "frozen_effect_family_count": len(frozen),
        "dev_test_family_intersection": 0,
        "chinese_source_normalized_query_intersection": len(
            ordinary_corpus & official_chinese
        ),
        "frozen_edit_and_chinese_log_normalized_query_intersection": len(
            model_chinese & official_chinese
        ),
        "mdn_and_original_exact_document_hash_intersection": len(
            mdn_articles & alternative_articles
        ),
        "document_domains_verified_disjoint": None,
        "publication_windows_verified_disjoint": None,
        "query_semantic_overlap": None,
        "official_blind_split_released_to_training": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("corpus", type=Path)
    parser.add_argument("du_retrieval_queries", type=Path)
    parser.add_argument("calibration_outcomes", type=Path)
    parser.add_argument("mdn_receipt", type=Path)
    parser.add_argument("frozen_corpus", type=Path)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    datasets, benchmarks = load_registry()
    fit, mdn, locked = (
        json.loads(p.read_text(encoding="utf8"))
        for p in (args.calibration_outcomes, args.mdn_receipt, args.frozen_corpus)
    )
    observations = inspect(args.corpus, args.du_retrieval_queries, fit, mdn, locked)
    args.receipt.parent.mkdir(parents=True, exist_ok=True)
    write(
        args.receipt,
        observations
        | {"dataset_count": len(datasets), "benchmark_count": len(benchmarks)},
    )


if __name__ == "__main__":
    main()
