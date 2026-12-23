"""Research-only measurements computed from retained article bytes."""

from collections import Counter
from collections.abc import Callable, Mapping, Sequence
from dataclasses import dataclass
from hashlib import sha256
from math import isfinite

from geo.document_processing.ir import DocumentIR
from geo.verification.independent_shadow import ClaimExtractor

Offsets = Callable[[str], Sequence[tuple[int, int]]]
POLICY = "plan002-local-evidence-v1-uncalibrated"
WEIGHTS = {"query_coverage": 0.25, "context_coverage": 0.75}


@dataclass(frozen=True)
class Chunk:
    start: int
    end: int


def slices(text: str, ir: DocumentIR, offsets: Offsets, mode: str, width: int = 96):
    """Character spans aligned to the exact supplied tokenizer offsets."""
    if width < 2 or mode not in {"fixed", "overlap", "structure", "sentence"}:
        raise ValueError("Invalid slicing policy.")
    if mode == "sentence":
        raw = text.encode()
        return tuple(
            Chunk(len(raw[: c.start].decode()), len(raw[: c.end].decode()))
            for c in ClaimExtractor().extract(raw)
        )
    regions = [(0, len(text))]
    if mode == "structure":
        regions = [
            (b.source_start, b.source_end)
            for b in ir.blocks
            if b.source_start is not None
            and b.source_end is not None
            and b.source_end > b.source_start
        ]
    result = []
    for start, end in regions:
        units = offsets(text[start:end])
        stride = width // 2 if mode == "overlap" else width
        for i in range(0, len(units), stride):
            window = units[i : i + width]
            result.append(Chunk(start + window[0][0], start + window[-1][1]))
            if i + width >= len(units):
                break
    return tuple(result)


def load_context(text, ranked, offsets: Offsets, budget: int, mode: str):
    if budget < 0 or mode not in {"prefix", "skip", "sentence"}:
        raise ValueError("Invalid context policy.")
    remaining, seen = budget, set()
    chosen = []
    for chunk in ranked:
        body = text[chunk.start : chunk.end]
        if mode == "sentence":
            raw = body.encode()
            pieces = [
                (len(raw[: c.start].decode()), len(raw[: c.end].decode()))
                for c in ClaimExtractor().extract(raw)
            ]
        else:
            pieces = [(0, len(body))]
        for start, end in pieces:
            span = Chunk(chunk.start + start, chunk.start + end)
            snippet = body[start:end]
            if not snippet.strip() or span in seen:
                continue
            units = offsets(snippet)
            if len(units) > remaining:
                if mode != "prefix":
                    continue
                if remaining:
                    clipped = Chunk(span.start, span.start + units[remaining - 1][1])
                    chosen.append(clipped)
                return tuple(chosen)
            seen.add(span)
            chosen.append(span)
            remaining -= len(units)
            if not remaining:
                return tuple(chosen)
    return tuple(chosen)


def measure(
    text: str,
    ir: DocumentIR,
    facets: tuple[str, ...],
    context: Sequence[Chunk],
    *,
    version: str | None = None,
    comparison_scope: str | None = None,
):
    """Only declared query conditions and input evidence are available to search."""
    raw = text.encode()
    if (
        sha256(raw).hexdigest() != ir.content_sha256
        or not facets
        or any(not facet.strip() for facet in facets)
    ):
        raise ValueError("Metrics require authentic parser bytes and query facets.")
    facets = tuple(dict.fromkeys(facets))
    claims = ClaimExtractor().extract(raw)
    keys = Counter(c.text.strip() for c in claims)
    evidence = {
        term: [(c.start, c.end) for c in claims if term in c.text] for term in facets
    }
    hits = {
        term: [
            n
            for n, span in enumerate(context, 1)
            if term in text[span.start : span.end]
        ]
        for term in facets
    }
    return {
        "article_version": version,
        "sha256": ir.content_sha256,
        "parser_version": ir.parser_version,
        "comparison_scope": comparison_scope,
        "query_facets": facets,
        "blocks": len(ir.blocks),
        "headings": [
            (b.heading_level, b.normalized_text) for b in ir.blocks if b.heading_level
        ],
        "claims": len(claims),
        "query_coverage": sum(term in text for term in facets) / len(facets),
        "context_coverage": sum(bool(v) for v in hits.values()) / len(facets),
        "all_facets_visible": all(hits.values()),
        "duplicate_claim_ratio": (len(claims) - len(keys)) / max(1, len(claims)),
        "query_evidence_bytes": evidence,
        "loaded_positions_chars": [(s.start, s.end) for s in context],
        "first_context_rank": {
            term: ranks[0] if ranks else None for term, ranks in hits.items()
        },
        "characters": len(text),
        "answer_support": None,
        "platform_gain": None,
        "causal_gain": None,
    }


def net_gain(
    base: Mapping, terminal: Mapping, costs: Sequence[float], *, accepted: bool
) -> float | None:
    if not accepted or any(
        base.get(key) != terminal.get(key)
        for key in ("comparison_scope", "query_facets", "parser_version")
    ):
        return None
    if any(not isfinite(cost) or cost < 0 for cost in costs):
        raise ValueError("Edit costs must be finite and nonnegative.")
    if not costs and base["sha256"] == terminal["sha256"]:
        return 0.0
    if any(base.get(k) is None or terminal.get(k) is None for k in WEIGHTS):
        return None
    delta = (
        0
        if base["sha256"] == terminal["sha256"]
        else sum(w * (terminal[k] - base[k]) for k, w in WEIGHTS.items())
    )
    return delta - sum(costs)
