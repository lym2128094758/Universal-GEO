"""Repeatable pre-fix repro and post-fix regression for unrestricted group ownership."""

import json
import os
from dataclasses import asdict
from pathlib import Path
from uuid import NAMESPACE_URL, UUID, uuid5

from geo.benchmark.sem002_corpus import corpus
from geo.document_processing.ir import parse_document
from geo.experiments.sentence_evidence import Support, assess, extract


def audit_article(article: str, family: str):
    raw = article.encode()
    ir = parse_document(
        raw,
        "markdown",
        version_id=uuid5(NAMESPACE_URL, family),
        tenant_id=UUID(int=1),
        source_uri="synthetic:sem002-r1",
        parser_version="wp08-ir-3",
    )
    return ir, extract(raw, ir)


def test_nonexistent_or_wrong_subject_cannot_borrow_groups():
    _, original = corpus()
    articles = {row["family"]: row["text"] for row in original}
    assert len(articles) == 12
    results = []
    for family, text in articles.items():
        ir, evidence = audit_article(text, family)
        for query in ("火星滑冰营适合哪些人？", "火星滑冰营有哪些服务？"):
            for source, blocks in (
                ("empty", ()),
                ("all", tuple(b.block_id for b in ir.blocks)),
            ):
                results.append(
                    {
                        "family": family,
                        "rank_scope": source,
                        "kind": "nonexistent",
                        "result": asdict(assess(query, evidence, blocks)),
                    }
                )
        if family == "S2-01":
            for query in ("石芽研修班有哪些服务？", "石芽研修班适合哪些人？"):
                results.append(
                    {
                        "family": family,
                        "rank_scope": "all",
                        "kind": "wrong_owner",
                        "result": asdict(
                            assess(query, evidence, [b.block_id for b in ir.blocks])
                        ),
                    }
                )
    if output := os.getenv("GEO_SEM002_R1_REPRO"):
        Path(output).write_text(
            json.dumps(results, ensure_ascii=False, default=str, indent=2),
            encoding="utf-8",
        )
    errors = [row for row in results if row["result"]["status"] == Support.SUPPORTED]
    assert not errors, (
        f"{len(errors)} / {len(results)} transferred another subject's attributes"
    )
