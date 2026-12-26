"""Use the formal sentence-evidence rules in the local read-only diagnosis."""

from collections.abc import Sequence
from hashlib import sha256

from geo.application.hybrid_retrieval import TOKENIZER_VERSION, RetrievalPolicy, bm25
from geo.experiments.sentence_evidence import VERSION, assess, extract


def source_support(text, ir, queries: Sequence[str]):
    raw = text.encode()
    items = extract(raw, ir)
    by_id = {row.evidence_id: row for row in items}
    blocks = {
        b.block_id: raw[b.source_byte_start : b.source_byte_end].decode()
        for b in ir.blocks
        if b.block_type == "PARAGRAPH"
        and b.source_byte_start is not None
        and b.source_byte_end is not None
    }
    policy = RetrievalPolicy()
    coords = {0: 0}
    offset = 0
    for index, ch in enumerate(text, 1):
        offset += len(ch.encode())
        coords[offset] = index

    def row(identifier):
        item = by_id[identifier]
        start, end = item.byte_start, item.byte_end
        return {
            "evidence_id": str(item.evidence_id),
            "block_id": str(item.block_id),
            "sentence_id": str(item.sentence_id),
            "article_utf8_bytes": [start, end],
            "start": coords[start],
            "end": coords[end],
            "sha256": sha256(raw[start:end]).hexdigest(),
            "kind": item.predicate,
            "subject": item.subject,
            "binding": item.subject_binding,
            "source_status": item.source_status,
            "truth_status": item.truth_status,
            "authorization": item.fact_authorization,
        }

    results = []
    for index, question in enumerate(queries):
        scores = bm25(question, blocks, k1=policy.k1, b=policy.b)
        ranked = sorted(
            (key for key, score in scores.items() if score > 0),
            key=lambda key: (-scores[key], str(key)),
        )[:5]
        if not any(ch.isalnum() for ch in question):
            results.append(
                {
                    "index": index,
                    "status": "UNKNOWN",
                    "support": [],
                    "contradictions": [],
                    "needs": [],
                }
            )
            continue
        verdict = assess(question, items, ranked)
        results.append(
            {
                "index": index,
                "status": verdict.status,
                "support": [
                    row(k)
                    for k in dict.fromkeys(
                        e for q in verdict.subquestions for e in q.support_ids
                    )
                ],
                "contradictions": [
                    row(k)
                    for k in dict.fromkeys(
                        e for q in verdict.subquestions for e in q.contradiction_ids
                    )
                ],
                "needs": [
                    {
                        "attribute": q.attribute,
                        "status": q.status,
                        "subject_binding": q.subject_match,
                        "reason": q.reason,
                    }
                    for q in verdict.subquestions
                ],
            }
        )
    return {
        "version": VERSION,
        "query_ranker": {"method": "BM25", "tokenizer": TOKENIZER_VERSION, "top_k": 5},
        "article_sha256": sha256(raw).hexdigest(),
        "queries": results,
        "scope": "SOURCE_ASSERTION_NOT_AUTHORIZATION",
    }
