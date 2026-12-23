"""Run an authorized, previously provisioned local NLI checkpoint on synthetic pairs."""

import argparse
import json
from pathlib import Path
from time import perf_counter

from geo.infrastructure.llm.local_nli import LocalTransformersNLI

PAIRS = (
    ("青石站只在周末提供急修。", "青石站工作日也提供急修。", "CONTRADICTION"),
    ("青石站只在周末提供急修。", "周六、周日之外，青石站不提供急修。", "ENTAILMENT"),
    ("青石站只在周末提供急修。", "青石站提供免费停车。", "NEUTRAL"),
)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("model", type=Path)
    parser.add_argument("output", type=Path)
    parser.add_argument("--device", default="cpu")
    args = parser.parse_args()
    start = perf_counter()
    model = LocalTransformersNLI(args.model, device=args.device)
    load_s = perf_counter() - start
    observations = []
    for premise, hypothesis, expected in PAIRS:
        start = perf_counter()
        result = model.infer(premise, hypothesis)
        observations.append(
            {
                "premise": premise,
                "hypothesis": hypothesis,
                "expected": expected,
                "label": result.label,
                "confidence": result.confidence,
                "elapsed_s": perf_counter() - start,
            }
        )
    args.output.write_text(
        json.dumps(
            {
                "version": model.version,
                "device": args.device,
                "load_s": load_s,
                "observations": observations,
            },
            ensure_ascii=False,
            indent=2,
        ),
        encoding="utf8",
    )


if __name__ == "__main__":
    main()
