from uuid import uuid4

from geo.application.embedding import MockEmbedding
from geo.infrastructure.llm.local_models import (
    Candidate,
    EmbeddingRegistry,
    EmbeddingSpace,
    LocalReranker,
    parse_document_page,
    rerank,
)


def test_existing_embedding_and_named_space():
    class Other(MockEmbedding):
        model_name = "other-fixture"

    first = EmbeddingSpace(MockEmbedding(), "l2")
    second = EmbeddingSpace(Other(), "l2")
    reg = EmbeddingRegistry([first, second])
    assert first.space_id != second.space_id
    assert len(reg.embed_texts(["fixture"], first.space_id)[0]) == 1024
    assert reg.provider(first.space_id).is_mock


def test_rerank_cannot_add_candidates_and_fallback_preserves_scope():
    docs = [Candidate(uuid4(), uuid4(), text, "fixture:source") for text in ("a", "b")]
    backend = LocalReranker(
        lambda: lambda query, texts, instruction: [0.1, 0.8], requires_instruction=True
    )
    ranking = rerank(backend, "fixture", docs, "instruction")
    assert [item.candidate for item in ranking] == docs[::-1]
    assert [item.original_rank for item in ranking] == [2, 1]
    fallback = rerank(backend, "fixture", docs)
    assert [item.candidate for item in fallback] == docs
    assert all(item.fallback for item in fallback)
    backend.close()
    assert backend.engine is None


def test_mock_ocr_stays_pending_review():
    page = parse_document_page(
        b"fixture",
        "read table",
        document_id=uuid4(),
        page=1,
        model_version="mock-v1",
        mock_text="fixture",
    )
    assert (
        page.is_mock and page.source_type == "OCR" and page.status == "PENDING_REVIEW"
    )
