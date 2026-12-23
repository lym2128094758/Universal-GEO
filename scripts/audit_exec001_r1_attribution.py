"""Rebuild GEO-EXEC-001 contributions from its frozen ranks and retained patches."""

import argparse
import json
from difflib import SequenceMatcher
from pathlib import Path

from geo.document_processing.knowledge_chunking import ChunkPolicy, slice_document
from geo.experiments.context_packing import Packing, Passage, Span, pack

POLICY = ChunkPolicy(chunk_size=300, min_chunk_size=80, chunk_overlap=30)


def chunk_map(body):
    return {
        f"target/{c.chunk_index}": c.chunk_text for c in slice_document(body, POLICY)
    }


def unique_range(body, quote):
    if body.count(quote) != 1:
        return None
    start = body.index(quote)
    return start, start + len(quote)


def conserved_intervals(before, after, patches):
    """Project only byte-identical runs through recorded edits."""
    source, candidate = before.encode(), after.encode()
    old = new = 0
    intervals = []
    for patch in sorted(patches, key=lambda p: p["original_byte_start"]):
        start, end = patch["original_byte_start"], patch["original_byte_end"]
        put = patch["after"].encode()
        old_block = patch["before"].encode()
        assert (
            source[start:end] == old_block
            and candidate[new + start - old : new + start - old + len(put)] == put
        )
        intervals.append((old, new, start - old))
        new += start - old
        for a, b, size in SequenceMatcher(
            None, old_block, put, autojunk=False
        ).get_matching_blocks():
            if size:
                intervals.append((start + a, new + b, size))
        old = end
        new += len(put)
    assert source[old:] == candidate[new:]
    intervals.append((old, new, len(source) - old))
    return intervals


def byte_anchors(body, chunks):
    result = {}
    for item, content in chunks.items():
        interval = unique_range(body, content)
        if interval:
            left, right = interval
            result[item] = (len(body[:left].encode()), len(body[:right].encode()))
    return result


def align(before, after, chunks, patches):
    intervals = conserved_intervals(before, after, patches)
    a, b = (
        byte_anchors(text, chunks[arm])
        for text, arm in ((before, "G00"), (after, "AUTO"))
    )
    scores = {}
    for key, (start, end) in a.items():
        for other, (left, right) in b.items():
            conserved = 0
            for x, y, length in intervals:
                conserved += max(
                    0, min(end - x, right - y, length) - max(start - x, left - y, 0)
                )
            if conserved / min(end - start, right - left) >= 0.5:
                scores[key, other] = conserved
    result = {}
    for (key, other), score in scores.items():
        if (
            score == max(s for (a_, _), s in scores.items() if a_ == key)
            and score == max(s for (_, b_), s in scores.items() if b_ == other)
            and sum(1 for (a_, _), s in scores.items() if a_ == key and s == score) == 1
            and sum(1 for (_, b_), s in scores.items() if b_ == other and s == score)
            == 1
        ):
            result[key] = other
    return result


def witness_spans(text, witnesses):
    facts = []
    qualifiers = []
    for fact, (quotes, conditions) in witnesses.items():
        for quote in quotes:
            location = text.find(quote)
            if location == -1:
                continue
            left = len(text[:location].encode())
            facts.append(Span(fact, left, left + len(quote.encode())))
            for qual, part in conditions.items():
                if part in quote:
                    start = left + len(quote[: quote.index(part)].encode())
                    qualifiers.append(Span(qual, start, start + len(part.encode())))
    return tuple(facts), tuple(qualifiers)


def analyze(record):
    before, after = (record["diff"][arm] for arm in ("before", "after"))
    variants = {"G00": before, "AUTO": after}
    chunks = {arm: chunk_map(body) for arm, body in variants.items()}
    paired = align(before, after, chunks, record["receipt"]["patches"])
    witnesses = record["frozen_references"]
    prior = record["studies"]["E3"]
    details = {}
    packed = {}
    for arm, body in variants.items():
        docs = {"target": body, **record["fixed_competition"]}
        pool = {
            f"{source}/{chunk.chunk_index}": (doc, chunk.chunk_text)
            for source, doc in docs.items()
            for chunk in slice_document(doc, POLICY)
        }
        data = prior["observations"][arm]["rrf"]
        ranking = data["chunk_ranks"]
        passages = []
        for item in ranking:
            key = item["key"]
            doc, quote = pool[key]
            role = "target" if key.startswith("target/") else "competitor"
            f, q = witness_spans(quote, witnesses) if role == "target" else ((), ())
            ranges = byte_anchors(doc, {key: quote})
            passages.append(
                Passage(
                    key, quote, f, q, role, ranges[key][0] if key in ranges else None
                )
            )
        fact_by_rank = [
            {"key": p.id, "rank": i, "fact_ids": sorted({f.id for f in p.facts})}
            for i, p in enumerate(passages, 1)
        ]
        topk = {
            str(k): sorted({f.id for p in passages[:k] for f in p.facts})
            for k in (1, 3, 5)
        }
        details[arm] = {
            "article_rank": [x["key"] for x in data["article_ranks"]],
            "physical_chunk_positions": fact_by_rank,
            "relevant_target_chunks": sum(bool(p.facts) for p in passages),
            "repeated_evidence_top3": sum(
                len({f.id for f in p.facts}) for p in passages[:3]
            )
            - len(topk["3"]),
            "fact_coverage_by_k": topk,
        }
        packed[arm] = [
            pack(passages, budget, policy)
            for policy in Packing
            for budget in (120, 256, 512, 1024)
        ]
    view = {
        "query": prior["query"],
        "preregistration_sha256": prior["preregistration_sha256"],
        "stable_mapping": paired,
        "stable_mapping_method": "mutual best conserved byte overlap, 50% minimum, unmatched remains unknown",
        "physical_ranking": details,
        "same_stable_fragments": [
            {
                "source_id": a,
                "candidate_id": b,
                "before": next(
                    i
                    for i in details["G00"]["physical_chunk_positions"]
                    if i["key"] == a
                ),
                "after": next(
                    i
                    for i in details["AUTO"]["physical_chunk_positions"]
                    if i["key"] == b
                ),
            }
            for a, b in paired.items()
        ],
        "real_answer_use": "NOT_RUN",
        "real_citation": "NOT_RUN",
    }
    return view, packed


def write(path, data):
    path.write_text(
        json.dumps(data, ensure_ascii=False, indent=2) + "\n", encoding="utf8"
    )


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("prior", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    corrigendum = args.output / "10_实验指标勘误"
    context = args.output / "11_上下文预算实验"
    for p in (corrigendum, context):
        p.mkdir(parents=True, exist_ok=True)
    summaries = {}
    for name in ("summary", "condition", "joint", "unit"):
        record = json.loads((args.prior / (name + ".json")).read_text(encoding="utf8"))
        view, packed = analyze(record)
        write(corrigendum / (name + ".json"), view)
        write(context / (name + ".json"), packed)
        summaries[name] = {
            arm: [
                {
                    k: r[k]
                    for k in ("policy", "budget", "used", "utilization", "contribution")
                }
                for r in rows
            ]
            for arm, rows in packed.items()
        }
    write(context / "装载覆盖汇总.json", summaries)


if __name__ == "__main__":
    main()
