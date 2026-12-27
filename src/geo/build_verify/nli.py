"""Optional local three-class ONNX classifier, never downloaded by this module."""

import argparse
import json
import re
from collections import Counter, OrderedDict
from hashlib import file_digest
from pathlib import Path
from time import perf_counter

from geo.verification.independent_shadow import Inference, NLIResult

UNKNOWN = NLIResult(Inference.UNKNOWN, None)


def labels(config):
    names = {"蕴含": "ENTAILMENT", "中立": "NEUTRAL", "矛盾": "CONTRADICTION"}
    values = {
        int(i): Inference(names.get(label, label.upper()))
        for i, label in config["id2label"].items()
    }
    if set(values) != {0, 1, 2} or set(values.values()) != {
        Inference.ENTAILMENT,
        Inference.NEUTRAL,
        Inference.CONTRADICTION,
    }:
        raise ValueError("Require explicit three-way NLI class order")
    return values


def chunks(premise, width):
    """Sentence-aligned chunks, splitting individual overlong sentences losslessly."""
    if width <= 0:
        raise ValueError("Require positive chunk width")
    current = ""
    for part in re.split(r"(?<=[。！？；\n])", premise):
        if current and len(current) + len(part) > width:
            yield current
            current = ""
        while len(part) > width:
            yield part[:width]
            part = part[width:]
        current += part
    if current:
        yield current


def pooled(results):
    if not results or any(item.label == Inference.UNKNOWN for item in results):
        return UNKNOWN
    verdicts = {x.label for x in results}
    if {Inference.ENTAILMENT, Inference.CONTRADICTION} <= verdicts:
        return UNKNOWN
    for label in (Inference.CONTRADICTION, Inference.ENTAILMENT, Inference.NEUTRAL):
        candidates = [x for x in results if x.label == label]
        if candidates:
            return max(candidates, key=lambda x: x.confidence)
    return UNKNOWN


class OfflineNLI:
    real_model = True

    def __init__(self, folder, *, batch_size=1, cache_size=256):
        folder = Path(folder).resolve(strict=True)
        config = json.loads((folder / "config.json").read_bytes())
        self.classes = labels(config)
        self.limit = int(config["max_position_embeddings"])
        if not (
            32 <= self.limit <= 8192
            and 1 <= batch_size <= 64
            and 0 <= cache_size <= 10000
        ):
            raise ValueError("Invalid NLI batch or context settings")
        self.batch = batch_size
        # Quantized inference can change a borderline label when its batch peers
        # change. Only singleton execution may populate the pair-keyed cache.
        self.cache_size = cache_size if batch_size == 1 else 0
        self.cache = OrderedDict()
        self.stats = Counter()
        files = [
            folder / name for name in ("model.onnx", "tokenizer.json", "config.json")
        ]
        hashes = []
        for path in files:
            with path.open("rb") as stream:
                hashes.append(file_digest(stream, "sha256").hexdigest())
        self.version = "local-nli:" + ":".join(hashes)
        self.inference_contract = f"{self.version}/batch-{batch_size}"
        self.stats["artifact_bytes"] = sum(path.stat().st_size for path in files)
        import onnxruntime as ort
        from tokenizers import Tokenizer

        self.tokenizer = Tokenizer.from_file(str(files[1]))
        self.tokenizer.no_truncation()
        self.tokenizer.no_padding()
        pad_id = int(config["pad_token_id"])
        pad_token = self.tokenizer.id_to_token(pad_id)
        if not pad_token:
            raise ValueError("Tokenizer has no matching padding token")
        self.tokenizer.enable_padding(pad_id=pad_id, pad_token=pad_token)
        options = ort.SessionOptions()
        options.intra_op_num_threads = 2
        self.session = ort.InferenceSession(
            str(files[0]), sess_options=options, providers=["CPUExecutionProvider"]
        )
        self.inputs = {i.name: i.type for i in self.session.get_inputs()}
        if not (
            {"input_ids", "attention_mask"}
            <= self.inputs.keys()
            <= {"input_ids", "attention_mask", "token_type_ids"}
            and set(self.inputs.values()) <= {"tensor(int64)", "tensor(int32)"}
            and any(
                item.name == "logits" and item.shape[-1] == 3
                for item in self.session.get_outputs()
            )
        ):
            raise ValueError("Unsupported ONNX classifier contract")

    def _batch(self, pairs):
        import numpy as np

        start = perf_counter()
        enc = self.tokenizer.encode_batch(pairs)
        fields = {
            "input_ids": "ids",
            "attention_mask": "attention_mask",
            "token_type_ids": "type_ids",
        }
        data = {
            name: np.asarray(
                [getattr(s, fields[name]) for s in enc],
                dtype=np.int64 if dtype == "tensor(int64)" else np.int32,
            )
            for name, dtype in self.inputs.items()
        }
        logits = self.session.run(["logits"], data)[0]
        if logits.shape != (len(pairs), 3):
            raise ValueError("Invalid NLI output")
        self.stats["batches"] += 1
        self.stats["pairs"] += len(pairs)
        self.stats["tokens"] += int(data["attention_mask"].sum())
        self.stats["largest_input_bytes"] = max(
            self.stats["largest_input_bytes"], sum(x.nbytes for x in data.values())
        )
        self.stats["seconds"] += perf_counter() - start
        predictions = []
        for row in logits:
            if not np.isfinite(row).all():
                predictions.append(UNKNOWN)
                continue
            weights = np.exp(row - row.max())
            index = int(weights.argmax())
            predictions.append(
                NLIResult(self.classes[index], float(weights[index] / weights.sum()))
            )
        return predictions

    def infer_many(self, pairs):
        pending = []
        result = {}
        keys = []
        for source, target in pairs:
            key = source, target
            keys.append(key)
            if key in result:
                continue
            if key in self.cache:
                result[key] = [self.cache[key]]
                self.cache.move_to_end(key)
                self.stats["cache_hits"] += 1
                continue
            result[key] = []
            if not source.strip() or not target.strip():
                continue
            for part in chunks(source, max(8, self.limit // 2)):
                if len(self.tokenizer.encode(part, target).ids) > self.limit:
                    result[key].append(UNKNOWN)
                    break
                pending.append((key, (part, target)))
        for i in range(0, len(pending), self.batch):
            window = pending[i : i + self.batch]
            for (key, _), prediction in zip(
                window, self._batch([item[1] for item in window]), strict=True
            ):
                result[key].append(prediction)
        output = []
        for key in keys:
            item = pooled(result[key])
            self.cache[key] = item
            if len(self.cache) > self.cache_size:
                self.cache.popitem(last=False)
            output.append(item)
        return output

    def infer(self, premise, hypothesis):
        return self.infer_many([(premise, hypothesis)])[0]


def evaluate(folder, data):
    model = OfflineNLI(folder)
    rows = [
        json.loads(line)
        for line in Path(data).read_text(encoding="utf-8-sig").splitlines()
        if line.strip()
    ]
    if not rows:
        raise ValueError("No evaluation rows")
    outcomes = model.infer_many([(r["premise"], r["hypothesis"]) for r in rows])
    confusion = Counter(
        f"{Inference(r['label']).value}/{item.label.value}"
        for r, item in zip(rows, outcomes, strict=True)
    )
    return {
        "model": model.version,
        "confusion": confusion,
        "resources": model.stats,
        "n": len(rows),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("folder", type=Path)
    parser.add_argument("jsonl", type=Path)
    args = parser.parse_args()
    print(json.dumps(evaluate(args.folder, args.jsonl), ensure_ascii=False, indent=2))
