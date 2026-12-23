"""Offline sequence classification for separately provisioned NLI checkpoints."""

from hashlib import file_digest
from math import isfinite
from pathlib import Path

from geo.verification.independent_shadow import Inference, NLIResult


class LocalTransformersNLI:
    """Load a local safetensors checkpoint without network or remote model code."""

    real_model = True

    def __init__(self, model_dir: Path, *, device: str = "cpu"):
        model_dir = model_dir.resolve(strict=True)
        weights = model_dir / "model.safetensors"
        with weights.open("rb") as stream:
            digest = file_digest(stream, "sha256").hexdigest()
        from transformers import AutoModelForSequenceClassification, AutoTokenizer

        self._tokenizer = AutoTokenizer.from_pretrained(
            model_dir, local_files_only=True, trust_remote_code=False
        )
        self._model = AutoModelForSequenceClassification.from_pretrained(
            model_dir,
            local_files_only=True,
            trust_remote_code=False,
            use_safetensors=True,
        )
        self._labels = {
            int(index): Inference(name.upper())
            for index, name in self._model.config.id2label.items()
        }
        if set(self._labels) != {0, 1, 2} or set(self._labels.values()) != {
            Inference.ENTAILMENT,
            Inference.CONTRADICTION,
            Inference.NEUTRAL,
        }:
            raise ValueError("Checkpoint must declare all three NLI labels.")
        self._limit = min(
            self._tokenizer.model_max_length,
            self._model.config.max_position_embeddings,
        )
        self._device = device
        self._model.to(device).eval()
        self.version = f"{model_dir.name}:weights-sha256:{digest}"

    def infer(self, premise: str, hypothesis: str) -> NLIResult:
        import torch

        if not premise.strip() or not hypothesis.strip():
            return NLIResult(Inference.UNKNOWN, None)
        pair = self._tokenizer(
            premise, hypothesis, truncation=False, return_tensors="pt"
        )
        if pair["input_ids"].shape[-1] > self._limit:
            return NLIResult(Inference.UNKNOWN, None)
        with torch.inference_mode():
            logits = self._model(**pair.to(self._device)).logits
            confidence, index = logits.float().softmax(dim=-1).max(dim=-1)
        score = confidence.item()
        if not isfinite(score):
            return NLIResult(Inference.UNKNOWN, None)
        return NLIResult(self._labels[index.item()], score)
