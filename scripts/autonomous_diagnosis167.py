"""Compare 70 known diagnosis families and a separate frozen complete-source cohort."""

import argparse
import json
import re
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.document_processing.studio_layout import structure
from geo.studio.article import parse_snapshot
from geo.studio.article_types import article_types
from geo.studio.intelligence import SPECS, diagnose
from geo.studio.opportunities import opportunities
from geo.studio.query_evidence import evidence_matches, understand
from scripts.run_local_patch118 import read_jsonl
from scripts.run_pipeline099 import write
from scripts.screen_real_markdown135 import parse


def project(rows):
    results = []
    for row in rows:
        source, query = row["source"], row["query"]
        layout = structure(source, parse_snapshot(source))
        report = diagnose(source, [query], extended=True)
        if any(
            source[a:b] != r["evidence"]
            for r in report["signals"]
            for a, b in [r["position"]]
        ):
            raise ValueError("detector evidence could not be recovered")
        detected = opportunities(report)
        results.append(
            {
                "family": row["family"],
                "source": source,
                "query": query,
                "diagnosis": report,
                "types": article_types(source, layout),
                "support": evidence_matches(
                    source, layout, understand(query, "HUMAN_WRITTEN")
                ),
                "opportunities": detected,
            }
        )
    return results


def freeze(args, historical):
    previous = {
        row["id"] for row in read_jsonl(args.freeze / "full-article-targets.jsonl")
    }
    previous.update(row["family"] for row in historical)
    for path in args.excluded:
        raw = path.read_text(encoding="utf8")
        previous.update(re.findall(r'"(?:family|slug)"\s*:\s*"(Web/[^"]+)"', raw))
    old_texts = {fingerprint(row["source"]) for row in historical}
    rows = []
    for item in sorted(
        read_jsonl(args.freeze / "full-article-catalog.jsonl"),
        key=lambda r: fingerprint(r["id"]),
    ):
        if item["id"] in previous:
            continue
        source, _, _ = parse(args.mdn / item["markdown_path"])
        if not 600 <= len(source) <= 7500 or fingerprint(source) in old_texts:
            continue
        title = item["title"].replace("\n", " ").strip()
        rows.append(
            {
                "family": item["id"],
                "source": source,
                "query": f"{title} 的使用条件和限制有哪些？",
                "article_kind": "NATURAL_COMPLETE_MDN",
                "query_kind": "HUMAN_TEMPLATE_FROM_SOURCE_TITLE",
                "sha256": fingerprint(source),
            }
        )
        old_texts.add(fingerprint(source))
        if len(rows) == 30:
            break
    return rows


def describe(rows):
    return {
        "families": len(rows),
        "cue_types": dict(
            Counter(
                c["problem_type"] for row in rows for c in row["diagnosis"]["signals"]
            )
        ),
        "without_located_issue": sum(not row["diagnosis"]["signals"] for row in rows),
        "observed_classes": dict(
            Counter(op["class"] for row in rows for op in row["opportunities"])
        ),
        "unknown_article_types": sum(row["types"]["unknown"] for row in rows),
        "with_lexical_support": sum(
            bool(row["support"]["supporting_anchors"]) for row in rows
        ),
        "with_independent_semantic_labels": 0,
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--historical", type=Path, required=True)
    p.add_argument("--freeze", type=Path, required=True)
    p.add_argument("--mdn", type=Path, required=True)
    p.add_argument("--excluded", type=Path, action="append", default=[])
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--aggregate", type=Path)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    historical = json.loads(args.historical.read_text(encoding="utf8"))
    fresh = freeze(args, historical)
    write(args.out / "frozen-full-intent-private-local.json", fresh)
    prior, holdout = project(historical), project(fresh)
    assert len(fresh) == 30 and not (
        {r["family"] for r in fresh} & {r["family"] for r in historical}
    )
    write(
        args.out / "diagnostic-matrices-private-local.json",
        {"old_development": prior, "new_diagnostics": holdout},
    )
    summary = {
        "known_development": describe(prior),
        "new_diagnostic_families": describe(holdout),
        "registered_cue_types": len(SPECS),
        "verified_generalization": False,
        "new_scope": "MDN unseen exact path and byte hash; semantic near-dup and human labels remain unassessed",
    }
    write(args.out / "aggregate.json", summary)
    if args.aggregate:
        write(args.aggregate, summary)
    print(json.dumps(summary, ensure_ascii=False))


if __name__ == "__main__":
    main()
