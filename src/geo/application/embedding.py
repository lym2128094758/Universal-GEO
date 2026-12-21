"""Replaceable embedding port with a deterministic mock implementation."""

from collections.abc import Sequence
from hashlib import sha256
from math import isfinite, sqrt
from typing import Protocol

from geo.document_processing.knowledge_chunking import TOKENS

DIMENSION = 1024


class EmbeddingProvider(Protocol):
    @property
    def model_name(self) -> str: ...

    @property
    def dimension(self) -> int: ...

    @property
    def provider_version(self) -> str: ...

    @property
    def is_mock(self) -> bool: ...

    def embed_texts(self, texts: Sequence[str]) -> Sequence[Sequence[float]]: ...


class MockEmbedding:
    model_name = "local-mock-token-hash"
    dimension = DIMENSION
    provider_version = "1"
    is_mock = True

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        result = []
        for text in texts:
            values = [0.0] * self.dimension
            for token in TOKENS.findall(text.casefold()) or ["<empty>"]:
                index = (
                    int.from_bytes(sha256(token.encode()).digest()[:4]) % self.dimension
                )
                values[index] += 1
            norm = sqrt(sum(value * value for value in values))
            result.append([value / norm for value in values])
        return result


def validated_vectors(provider: EmbeddingProvider, texts: Sequence[str]) -> list[str]:
    """Convert finite, nonzero vectors to validated pgvector literals."""
    if (
        provider.dimension != DIMENSION
        or not provider.model_name.strip()
        or not provider.provider_version.strip()
        or not isinstance(provider.is_mock, bool)
    ):
        raise ValueError("Embedding metadata is invalid or incompatible.")
    vectors = provider.embed_texts(texts)
    if len(vectors) != len(texts):
        raise ValueError("Embedding batch cardinality mismatch.")
    literals = []
    for vector in vectors:
        if len(vector) != DIMENSION:
            raise ValueError("Embedding dimension mismatch.")
        values = [float(value) for value in vector]
        if not all(isfinite(value) for value in values):
            raise ValueError("Non-finite embedding.")
        scale = max(map(abs, values))
        if scale == 0:
            raise ValueError("Zero embedding is incompatible with cosine similarity.")
        normalized = [value / scale for value in values]
        literals.append("[" + ",".join(map(str, normalized)) + "]")
    return literals
