"""Independently reconcile local study records against source and assignment boundaries."""

import argparse
import json
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from scripts.autonomous_cross_corpus190 import (
    assigned_protocols,
    reconcile_generation_cache,
)
from scripts.geo_research_runner import store


def read(root, name):
    return json.loads((root / name).read_text(encoding="utf8"))


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def audit(root):
    corpus = read(root / "BUILD-187", "natural-corpus-private-local.json")
    docs = {row["family"]: row for row in corpus}
    require(len(docs) == len(corpus), "duplicate source family")
    require(
        len({row["projected_sha256"] for row in corpus}) == len(corpus),
        "duplicate full projection",
    )
    snapshots = {}
    for path in (root / "BUILD-187" / "pages").glob("*.json"):
        raw = read(path.parent, path.name)
        key = f"{raw['site']}/{raw['page_id']}/{raw['latest']['id']}"
        previous = snapshots.setdefault(key, raw)
        require(previous["html"] == raw["html"], "revision has inconsistent raw HTML")
    for row in corpus:
        require(
            row["projected_sha256"] == fingerprint(row["research_text"]),
            "projection hash mismatch",
        )
        key = f"{row['family']}/{row['latest']['id']}"
        require(key in snapshots, "source revision missing from local snapshots")
    probes = read(root / "BUILD-189", "original-only-annotations-private-local.json")
    splits = {}
    probe_ids = set()
    for row in probes:
        doc = docs[row["family"]]
        key = row["family"], row["text"]
        require(key not in probe_ids, "duplicate probe assignment")
        probe_ids.add(key)
        split = splits.setdefault(row["near_group"], row["split"])
        require(split == row["split"], "source-family split leak")
        a, b = row["answer_scope"]
        require(
            row["source_revision"] == doc["latest"]["id"]
            and 0 <= a < b <= len(doc["research_text"]),
            "probe span or revision mismatch",
        )
    experiment = root / "BUILD-190"
    panel = read(experiment, "design-private-local.json")
    contexts = read(experiment, "context-observations-private-local.json")
    keys = {(r["family"], r["competition_size"], r["tokens"]) for r in contexts}
    require(len(keys) == len(contexts), "duplicate context measurement")
    receipts = read(experiment, "generations-private-local.json")
    cases = assigned_protocols(panel)
    require(set(receipts) == set(cases), "generation assignment incomplete")
    for entry in panel:
        doc = docs[entry["family"]]
        a, b = entry["prefix_gold_span"]
        require(
            doc["research_text"] == entry["original"]
            and entry["answer_literal"] in doc["research_text"][a:b]
            and (entry["family"], entry["query"]) in probe_ids,
            "generation source, query or anchor mismatch",
        )
    # Original receipts predate hash-bound checkpoints. Validate their contexts and
    # grades against the saved historical design without altering original receipts.
    checked = {
        key: row | {"assignment_sha256": row.get("assignment_sha256", cases[key][-1])}
        for key, row in receipts.items()
    }
    reconcile_generation_cache(cases, checked)
    exact = Counter()
    for key, (entry, protocol, view, _, anchor, _) in cases.items():
        record = checked[key]
        by_id = {part["alias"]: part for part in view}
        if protocol == "ALIASES_PRESERVED_REMOVAL":
            fixed = cases[entry["family"] + "/FIXED"][2]
            require(
                view == [p for p in fixed if p["role"] != "target"], "ablation drift"
            )
        try:
            raw = record["raw_model"]["text"]
            normalized = json.loads(
                raw.strip().removeprefix("```json").removesuffix("```").strip()
            )
            answer = normalized["answer"]
            citations = normalized["citations"]
            if not isinstance(answer, str) or not isinstance(citations, list):
                raise TypeError("invalid receipt field types")
        except (TypeError, ValueError, KeyError):
            require(not record["grade"]["parse_ok"], "parse classification mismatch")
            continue
        hit = False
        for citation in citations:
            if not isinstance(citation, dict):
                continue
            alias = citation.get("source")
            quote = citation.get("quote")
            if not isinstance(alias, str) or not isinstance(quote, str):
                continue
            item = by_id.get(alias)
            if (
                item
                and item["role"] == "target"
                and anchor in quote.strip()
                and quote.strip() in item["text"]
                and anchor in answer
            ):
                hit = True
        require(record["grade"]["effective_target_literal"] == hit, "grade drift")
        exact[protocol] += hit
    showcase = read(root / "BUILD-214", "complete-showcase-private-local.json")
    for row in showcase:
        require(row["source"] == docs[row["family"]]["research_text"], "showcase drift")
        candidate = row["candidate"]
        if candidate:
            patch = candidate["patch"]
            a, b = patch["start"], patch["end"]
            require(
                row["source"][a:b] == patch["before"]
                and row["source"][:a] + patch["after"] + row["source"][b:]
                == candidate["candidate"],
                "showcase patch does not replay",
            )
        require(
            row["final"] == row["source"]
            or (
                candidate is not None
                and candidate["verdict"] == "PASS"
                and row["final"] == candidate["candidate"]
                and not row["BM25_512_literal_before"]
                and row["BM25_512_literal_candidate"]
            ),
            "retained candidate lacks verified gain",
        )
    return {
        "source_versions_checked": len(docs),
        "unique_probe_assignments_checked": len(probe_ids),
        "unique_context_assignments_checked": len(keys),
        "generation_receipts_regraded": len(receipts),
        "complete_drafts_replayed": len(showcase),
        "exact_answer_and_target_quote": dict(exact),
        "generation_run_count": 0,
        "legacy_receipts_lacked_original_prompt_hash": any(
            "assignment_sha256" not in r for r in receipts.values()
        ),
        "cross_dataset_semantic_leakage_checked": False,
        "human_blind_review": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = audit(args.root)
    store(args.output, result)
    print(json.dumps(result))


if __name__ == "__main__":
    main()
