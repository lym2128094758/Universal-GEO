"""Compute a research state from an exact article version returned by WP05/WP12."""

from dataclasses import dataclass
from hashlib import sha256
from uuid import UUID

from geo.decision.plan002_state import Offsets, load_context, measure, slices
from geo.document_processing.ir import PASTE_PARSER_VERSION, parse_document
from geo.experiments.local_pilot_retrieval import rank


@dataclass(frozen=True)
class ArticleStateProvider:
    offsets: Offsets
    tokenizer_revision: str
    budget: int = 256

    def observe(
        self,
        raw: bytes,
        *,
        expected_sha256: str,
        tenant: UUID,
        version: UUID,
        query: str,
        facets: tuple[str, ...],
    ) -> dict:
        """Offer observables only. Retention validation and approval precede this call."""
        if sha256(raw).hexdigest() != expected_sha256:
            raise ValueError("ARTICLE_STATE_RETENTION_MISMATCH")
        text = raw.decode("utf8")
        ir = parse_document(
            raw,
            "markdown",
            version_id=version,
            tenant_id=tenant,
            source_uri="plan002:retained",
            parser_version=PASTE_PARSER_VERSION,
        )
        chunks = slices(text, ir, self.offsets, "structure")
        docs = {str(i): text[c.start : c.end] for i, c in enumerate(chunks)}
        orders = rank(query, docs, None)["bm25"] if docs else ()
        selected = load_context(
            text,
            [chunks[int(x["key"])] for x in orders],
            self.offsets,
            self.budget,
            "sentence",
        )
        return measure(
            text,
            ir,
            facets,
            selected,
            version=str(version),
            comparison_scope=f"bm25:structure:sentence:{self.budget}:{self.tokenizer_revision}",
        ) | {
            "retrieval_rank": orders,
            "chunk_spans_chars": [(c.start, c.end) for c in chunks],
            "tokenizer_revision": self.tokenizer_revision,
        }
