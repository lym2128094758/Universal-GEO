import pytest

from geo.application.embedding import DIMENSION, MockEmbedding, validated_vectors


def test_mock_embedding_is_stable_and_labelled() -> None:
    provider = MockEmbedding()
    assert (
        provider.is_mock
        and provider.dimension == DIMENSION
        and "mock" in provider.model_name
    )
    one = provider.embed_texts(["fixture 中文"])
    assert one == provider.embed_texts(["fixture 中文"])
    assert len(one[0]) == DIMENSION
    assert validated_vectors(provider, ["fixture 中文"])[0].startswith("[")


class NonFiniteMock(MockEmbedding):
    def embed_texts(self, texts):
        return [[float("nan")] * DIMENSION for _ in texts]


def test_non_finite_vector_is_rejected() -> None:
    with pytest.raises(ValueError, match="Non-finite"):
        validated_vectors(NonFiniteMock(), ["fixture"])
