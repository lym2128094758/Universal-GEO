"""WP06 embedding interop and lazy offline local models."""

from collections.abc import Callable, Sequence
from dataclasses import dataclass
from hashlib import sha256
from json import dumps, loads
from math import isfinite, sqrt
from pathlib import Path
from threading import Lock
from typing import Protocol
from uuid import UUID

from geo.application.embedding import EmbeddingProvider, validated_vectors
from geo.infrastructure.llm.adapter import ModelError


@dataclass(frozen=True)
class EmbeddingSpace:
    provider: EmbeddingProvider
    normalization: str

    def __post_init__(self) -> None:
        if self.normalization not in {"l2", "max_abs"}:
            raise ValueError("Unknown embedding normalization.")

    @property
    def space_id(self) -> str:
        p = self.provider
        return sha256(
            dumps(
                [
                    p.model_name,
                    p.dimension,
                    p.provider_version,
                    p.is_mock,
                    self.normalization,
                ]
            ).encode()
        ).hexdigest()


class EmbeddingRegistry:
    def __init__(self, spaces: Sequence[EmbeddingSpace]) -> None:
        self.spaces = {space.space_id: space for space in spaces}
        if len(self.spaces) != len(spaces):
            raise ValueError("Duplicate embedding space.")

    def provider(self, space_id: str) -> EmbeddingProvider:
        if space_id not in self.spaces:
            raise ModelError("ERR_MODEL_CAPABILITY_UNAVAILABLE")
        return self.spaces[space_id].provider

    def embed_texts(
        self, texts: Sequence[str], space_id: str
    ) -> Sequence[Sequence[float]]:
        vectors = [
            loads(vector)
            for vector in validated_vectors(self.provider(space_id), texts)
        ]
        if self.spaces[space_id].normalization == "max_abs":
            return vectors
        return [
            [value / norm for value in vector]
            for vector in vectors
            for norm in [sqrt(sum(value * value for value in vector))]
        ]


class LocalOnnxEmbedding:
    """BGE-M3 exported dense vectors, normalized L2. Load strictly from disk."""

    dimension = 1024
    is_mock = False
    normalization = "l2"

    def __init__(
        self,
        model_path: Path,
        tokenizer_path: Path,
        *,
        provider_version: str,
        model_name: str = "bge-m3-onnx-int8",
        max_length: int = 512,
        batch_size: int = 8,
    ) -> None:
        if not (provider_version and 1 <= batch_size <= 32 and 8 <= max_length <= 8192):
            raise ValueError(
                "Explicit model version and bounded local batching are required."
            )
        self.model_name, self.provider_version = model_name, provider_version
        self.model_path, self.tokenizer_path = model_path, tokenizer_path
        self.max_length, self.batch_size = max_length, batch_size
        self._runtime = None
        self._lock = Lock()

    def _load(self):
        import onnxruntime
        from tokenizers import Tokenizer

        if not self.model_path.is_file() or not self.tokenizer_path.is_file():
            raise ModelError("ERR_MODEL_CAPABILITY_UNAVAILABLE")
        tokenizer = Tokenizer.from_file(str(self.tokenizer_path))
        pad_id = tokenizer.token_to_id("<pad>")
        if pad_id is None:
            raise ModelError("ERR_MODEL_CAPABILITY_UNAVAILABLE")
        tokenizer.enable_padding(pad_id=pad_id, pad_token="<pad>")
        tokenizer.enable_truncation(max_length=self.max_length)
        options = onnxruntime.SessionOptions()
        options.intra_op_num_threads = 2
        session = onnxruntime.InferenceSession(
            str(self.model_path),
            sess_options=options,
            providers=["CPUExecutionProvider"],
        )
        output = next(
            (o for o in session.get_outputs() if o.name == "dense_vecs"), None
        )
        if output is None or output.shape[-1] != self.dimension:
            raise ModelError("ERR_MODEL_CAPABILITY_UNAVAILABLE")
        return tokenizer, session

    def embed_texts(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        import numpy as np

        with self._lock:
            if self._runtime is None:
                self._runtime = self._load()
            tokenizer, session = self._runtime
            vectors = []
            for index in range(0, len(texts), self.batch_size):
                batch = tokenizer.encode_batch(
                    list(texts[index : index + self.batch_size])
                )
                dense = session.run(
                    ["dense_vecs"],
                    {
                        "input_ids": np.asarray(
                            [item.ids for item in batch], dtype=np.int64
                        ),
                        "attention_mask": np.asarray(
                            [item.attention_mask for item in batch], dtype=np.int64
                        ),
                    },
                )[0]
                norm = np.linalg.norm(dense, axis=1, keepdims=True)
                if not np.isfinite(dense).all() or (norm == 0).any():
                    raise ModelError("ERR_EMBEDDING_UNAVAILABLE")
                vectors.extend((dense / norm).tolist())
            return vectors

    def close(self) -> None:
        with self._lock:
            self._runtime = None


@dataclass(frozen=True)
class Candidate:
    document_id: UUID
    chunk_id: UUID
    text: str
    source_uri: str


@dataclass(frozen=True)
class Ranked:
    candidate: Candidate
    original_rank: int
    rank: int
    score: float | None
    is_mock: bool
    fallback: bool


class Reranker(Protocol):
    is_mock: bool

    def score(
        self, query: str, docs: Sequence[str], instruction: str
    ) -> Sequence[float]: ...


class LocalReranker:
    """Lazy local score engine. BGE uses pairs; Qwen must supply an instruction-aware backend."""

    is_mock = False

    def __init__(
        self,
        loader: Callable[[], Callable[[str, Sequence[str], str], Sequence[float]]],
        *,
        requires_instruction: bool = False,
    ) -> None:
        self.loader = loader
        self.requires_instruction = requires_instruction
        self.engine = None
        self.lock = Lock()

    def score(
        self, query: str, docs: Sequence[str], instruction: str
    ) -> Sequence[float]:
        if self.requires_instruction and not instruction.strip():
            raise ModelError("ERR_SCHEMA_INVALID")
        with self.lock:
            if self.engine is None:
                self.engine = self.loader()
            return self.engine(query, docs, instruction)

    def close(self) -> None:
        with self.lock:
            self.engine = None


def rerank(
    engine: Reranker, query: str, docs: Sequence[Candidate], instruction: str = ""
) -> list[Ranked]:
    original = list(enumerate(docs, start=1))
    try:
        scores = [
            float(score)
            for score in engine.score(query, [doc.text for doc in docs], instruction)
        ]
        if len(scores) != len(docs) or not all(map(isfinite, scores)):
            raise ModelError("ERR_PROVIDER_RESPONSE")
    except Exception:  # noqa: BLE001 - failed model interaction retains exactly the authorized order
        return [
            Ranked(doc, rank, rank, None, engine.is_mock, True)
            for rank, doc in original
        ]
    ordered = sorted(original, key=lambda item: (-scores[item[0] - 1], item[0]))
    return [
        Ranked(doc, old, rank, scores[old - 1], engine.is_mock, False)
        for rank, (old, doc) in enumerate(ordered, 1)
    ]


@dataclass(frozen=True)
class OCRPage:
    document_id: UUID
    page: int
    object_sha256: str
    model_version: str
    elapsed_ms: int
    text: str
    source_type: str = "OCR"
    status: str = "PENDING_REVIEW"
    is_mock: bool = True


def parse_document_page(
    data: bytes,
    prompt: str,
    *,
    document_id: UUID,
    page: int,
    model_version: str,
    mock_text: str,
) -> OCRPage:
    if not data or not prompt.strip() or page < 1 or not model_version:
        raise ModelError("ERR_SCHEMA_INVALID")
    return OCRPage(
        document_id, page, sha256(data).hexdigest(), model_version, 0, mock_text
    )
