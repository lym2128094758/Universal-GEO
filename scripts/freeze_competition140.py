"""Freeze natural excerpts, complete articles, and original-only difficulty groups."""

import argparse
import json
import re
import subprocess
from collections import Counter, defaultdict
from math import log1p
from pathlib import Path

import yaml

from geo.application.hybrid_retrieval import RetrievalPolicy, tokenize
from geo.build_strategy import fingerprint
from scripts.import_real117 import family_groups, jsonl
from scripts.run_local_patch118 import read_jsonl
from scripts.run_pipeline099 import write


class OriginalIndex:
    def __init__(self, rows):
        self.policy = RetrievalPolicy()
        self.index = defaultdict(dict)
        self.lengths = {}
        for row in rows:
            key = row["id"]
            counts = Counter(tokenize(row["text"]))
            self.lengths[key] = sum(counts.values())
            for token, n in counts.items():
                self.index[token][key] = n
        self.average = sum(self.lengths.values()) / len(self.lengths)

    def ordering(self, query):
        k1, b = self.policy.k1, self.policy.b
        scores = Counter()
        for token in sorted(set(tokenize(query))):
            matches = self.index.get(token, {})
            weight = log1p(
                (len(self.lengths) - len(matches) + 0.5) / (len(matches) + 0.5)
            )
            for key, count in matches.items():
                factor = k1 * (1 - b + b * self.lengths[key] / self.average)
                scores[key] += weight * count * (k1 + 1) / (count + factor)
        return sorted(scores, key=lambda key: (-scores[key], key))


def cmrc_panel(dataset, exclusions):
    all_documents = list(read_jsonl(dataset / "documents.jsonl"))
    documents = {r["id"]: r for r in all_documents if r["dataset"] == "cmrc"}
    queries = {
        r["id"]: r
        for r in read_jsonl(dataset / "queries.jsonl")
        if r["dataset"] == "cmrc"
    }
    by_document = defaultdict(list)
    for row in read_jsonl(dataset / "qrels.jsonl"):
        if row["document_id"] in documents and row["source_answer_spans"]:
            by_document[row["document_id"]].append(row)
    targets, questions, seen = [], [], set(exclusions)
    for label, upstream in (("held_out", "test"), ("development", "dev")):
        for doc in sorted(documents.values(), key=lambda row: fingerprint(row["id"])):
            if (
                doc["group_split"] != upstream
                or doc["family"] in seen
                or not 220 <= len(doc["text"]) <= 1800
            ):
                continue
            judgments = sorted(
                by_document[doc["id"]], key=lambda row: fingerprint(row["query_id"])
            )
            if len(judgments) < 3:
                continue
            sample = []
            distinct = set()
            for judgment in judgments:
                query = queries[judgment["query_id"]]
                if query["query"] not in distinct:
                    distinct.add(query["query"])
                    sample.append(
                        query
                        | {
                            "evidence": judgment["source_answer_spans"],
                            "adjudicated_target": doc["id"],
                            "evaluation_split": label,
                        }
                    )
                if len(sample) == 3:
                    break
            if len(sample) != 3:
                continue
            seen.add(doc["family"])
            targets.append(doc | {"evaluation_split": label})
            questions.extend(sample)
            if sum(r["evaluation_split"] == label for r in targets) == (
                70 if label == "held_out" else 30
            ):
                break
    pool = []
    for label, upstream in (("held_out", "test"), ("development", "dev")):
        for doc in sorted(
            all_documents,
            key=lambda row: (row["dataset"] != "cmrc", fingerprint(row["id"])),
        ):
            if (
                doc["family"] not in seen
                and 160 <= len(doc["text"]) <= 1800
                and doc["dataset"] in {"cmrc", "miracl"}
                and doc["group_split"] == upstream
            ):
                seen.add(doc["family"])
                pool.append(doc | {"evaluation_split": label})
            if sum(r["evaluation_split"] == label for r in pool) == 1000:
                break
    return targets, questions, pool


def intent(question):
    for label, pattern in (
        ("PRICE_COST", r"价格|费用|票价|收费|多少钱|成本"),
        ("AUDIENCE", r"面向|哪些人|适合谁|面向人群"),
        ("COMPARISON", r"比较|不同|区别|相同点"),
        ("CONDITIONAL", r"条件|前提|情况下"),
        ("DECISION", r"怎么选|如何选择|推荐"),
        ("REVERSE", r"除外|不包括|不能|不符合"),
    ):
        if re.search(pattern, question):
            return label
    return "FACTUAL_UNAUDITED"


def baseline(targets, questions, pool):
    documents = {r["id"]: r for r in [*targets, *pool]}
    indexes = {
        label: OriginalIndex(
            [d for d in documents.values() if d["evaluation_split"] == label]
        )
        for label in ("held_out", "development")
    }
    for row in questions:
        doc = documents[row["adjudicated_target"]]
        ranks = indexes[row["evaluation_split"]].ordering(row["query"])
        position = ranks.index(doc["id"]) + 1 if doc["id"] in ranks else None
        separated = max(a for a, _ in row["evidence"]) - min(
            a for a, _ in row["evidence"]
        )
        flags = []
        if position is None or position > 5:
            flags.append("OUTSIDE_TOP5")
        if all(a >= len(doc["text"]) // 2 for a, _ in row["evidence"]):
            flags.append("ALL_ANNOTATED_SPANS_IN_BACK_HALF")
        if separated > 160 and len(row["evidence"]) > 1:
            flags.append("DISPERSED_ALTERNATIVE_SPANS")
        row.update(
            {
                "baseline_target_rank": position,
                "baseline_top20": ranks[:20],
                "challenge_flags": flags,
                "query_intent_lexical": intent(row["query"]),
            }
        )
    return questions


def mdn_articles(root, previously_used):
    snapshot = subprocess.check_output(
        ["git", "-C", str(root), "rev-parse", "HEAD"], text=True
    ).strip()
    if not snapshot.startswith("958911e"):
        raise ValueError("unexpected MDN source version")
    docs = []
    for path in sorted((root / "files/zh-cn/web").rglob("index.md")):
        relative = path.relative_to(root).as_posix()
        if not relative.startswith(("files/zh-cn/web/html/", "files/zh-cn/web/css/")):
            continue
        raw = path.read_bytes().decode("utf-8")
        parts = raw.replace("\r\n", "\n").split("---\n", 2)
        if len(parts) != 3:
            continue
        try:
            meta = yaml.safe_load(parts[1])
            title, slug = meta["title"], meta["slug"]
        except (TypeError, KeyError, yaml.YAMLError):
            continue
        if (
            not isinstance(title, str)
            or not isinstance(slug, str)
            or not parts[2].strip()
        ):
            continue
        docs.append(
            {
                "id": slug,
                "title": title,
                "text": parts[2],
                "markdown_path": relative,
                "sha256_original_file": fingerprint(raw),
                "source_domain": "developer.mozilla.org",
                "source_family": slug,
                "source_kind": "NATURAL_FULL_MARKDOWN",
                "license": "CC BY-SA 2.5 prose",
                "license_scope": "published MDN prose; source-code examples have separate terms",
                "source_revision": snapshot,
                "observed_industry": "SOFTWARE_TECHNICAL_DOCUMENTATION",
            }
        )
    families, duplicate_counts = family_groups(docs)
    excluded_groups = {families[d["id"]] for d in docs if d["id"] in previously_used}
    seen = set(excluded_groups)
    chosen = []
    for doc in sorted(docs, key=lambda r: fingerprint(r["id"])):
        key = families[doc["id"]]
        if key in seen or not 800 <= len(doc["text"]) <= 12000:
            continue
        seen.add(key)
        chosen.append(
            doc
            | {
                "family": key,
                "evaluation_split": "held_out" if len(chosen) < 70 else "development",
            }
        )
        if len(chosen) == 100:
            break
    return docs, chosen, dict(duplicate_counts)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--dataset", type=Path, required=True)
    p.add_argument("--mdn", type=Path, required=True)
    p.add_argument("--prior-panel", type=Path, required=True)
    p.add_argument("--prior-mdn", type=Path)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--aggregate", type=Path)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    raw = json.loads(args.prior_panel.read_text(encoding="utf8"))
    if isinstance(raw, dict):
        raw = next(
            v for v in raw.values() if isinstance(v, list) and v and "source" in v[0]
        )
    excluded_cmrc = {r["family"] for r in raw}
    prior_mdn = set()
    if args.prior_mdn:
        known = args.prior_mdn.read_text(encoding="utf8")
        prior_mdn = set(re.findall(r'"slug"\s*:\s*"([^"]+)"', known))
    targets, queries, peers = cmrc_panel(args.dataset, excluded_cmrc)
    queries = baseline(targets, queries, peers)
    print(
        f"Frozen {len(targets)} excerpt targets, {len(queries)} questions, {len(peers)} competitors",
        flush=True,
    )
    for name, rows in (
        ("excerpt-targets", targets),
        ("excerpt-queries", queries),
        ("excerpt-competitors", peers),
    ):
        jsonl(args.out / f"{name}.jsonl", rows)
    articles, full_targets, duplicates = mdn_articles(args.mdn, prior_mdn)
    jsonl(args.out / "full-article-targets.jsonl", full_targets)
    jsonl(args.out / "full-article-catalog.jsonl", articles)
    hashes = {
        p.name: fingerprint(p.read_text(encoding="utf8"))
        for p in sorted(args.out.glob("*.jsonl"))
    }
    summary = {
        "schema": "competition-natural-freeze-v1",
        "natural_excerpt_families": dict(
            Counter(d["evaluation_split"] for d in targets)
        ),
        "human_authored_comprehension_queries": dict(
            Counter(q["evaluation_split"] for q in queries)
        ),
        "unique_competitor_excerpt_families": dict(
            Counter(d["evaluation_split"] for d in peers)
        ),
        "competitor_sources": dict(Counter(d["dataset"] for d in peers)),
        "full_article_families_separate": dict(
            Counter(d["evaluation_split"] for d in full_targets)
        ),
        "full_markdown_catalog_records": len(articles),
        "full_article_revision": full_targets[0]["source_revision"]
        if full_targets
        else None,
        "near_duplicate_audit_mdn": duplicates,
        "excluded_prior_cmrc_target_families": len(excluded_cmrc),
        "prior_mdn_slugs_excluded_where_present": len(prior_mdn),
        "difficulty_only_from_original": dict(
            Counter(flag for q in queries for flag in q["challenge_flags"])
        ),
        "challenge_query_count": sum(bool(q["challenge_flags"]) for q in queries),
        "lexical_intent_candidates_unreviewed": dict(
            Counter(q["query_intent_lexical"] for q in queries)
        ),
        "fully_labeled_ten_intents": False,
        "verified_industry_domains": ["software_technical_documentation"],
        "hashed_local_artifacts": hashes,
        "relevance_boundary": "CMRC labeled target only; unjudged rivals and cross-source completeness unknown",
    }
    write(args.out / "aggregate.json", summary)
    if args.aggregate:
        write(
            args.aggregate,
            summary
            | {
                "full_article_revision": (summary["full_article_revision"] or "")[:7]
                or None,
                "hashed_local_artifacts": {
                    key: {"file_sha256": value} for key, value in hashes.items()
                },
            },
        )


if __name__ == "__main__":
    main()
