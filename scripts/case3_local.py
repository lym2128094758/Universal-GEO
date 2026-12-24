"""Re-check the approved local article. Emit only counts, positions and hashes."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

from geo.studio.deep3 import diagnose


def run(article, metadata, questions):
    raw = article.read_bytes()
    if (
        sha256(raw).hexdigest()
        != json.loads(metadata.read_text(encoding="utf-8-sig"))["original_sha256"]
    ):
        raise ValueError("CASE-001 source hash mismatch")
    text = raw.decode("utf-8-sig")
    qs = json.loads(questions.read_text(encoding="utf-8-sig"))
    d = diagnose(text, [r["question"] for r in qs], industry="教育")
    g = d["graph"]
    positions = {s["id"]: [s["start"], s["end"]] for s in g["sentences"]}
    if not all(text[s["start"] : s["end"]] == s["text"] for s in g["sentences"]):
        raise ValueError("offset mismatch")
    return {
        "case": "CASE-001",
        "version": d["version"],
        "sha256": g["sha256"],
        "counts": g["counts"],
        "frozen": len(d["frozen_features"]),
        "candidates": d["candidate_features"],
        "queries": [
            {
                **{
                    k: q[k]
                    for k in (
                        "query_index",
                        "purpose",
                        "intent",
                        "status",
                        "score",
                        "gap",
                        "sentence_id",
                    )
                },
                "span": positions.get(q["sentence_id"]),
                "reference_intent": qs[q["query_index"]]["manual_intent"],
            }
            for q in d["queries"]
        ],
        "offsets_verified": len(positions),
        "authorization": "UNKNOWN",
        "external_requests": 0,
    }


if __name__ == "__main__":
    cli = argparse.ArgumentParser()
    for x in ("article", "metadata", "questions", "output"):
        cli.add_argument(x, type=Path)
    args = cli.parse_args()
    result = run(args.article, args.metadata, args.questions)
    args.output.parent.mkdir(exist_ok=True, parents=True)
    with args.output.open("x", encoding="utf8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
