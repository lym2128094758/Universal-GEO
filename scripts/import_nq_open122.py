"""Import authorized Natural Questions Open validation prompts for source-origin audits."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

import duckdb
import httpx

REVISION = "5dd9790a83002ad084ddeb7c420dc716852c6f28"  # pragma: allowlist secret
PARQUET_SHA256 = "b074bed0bccb56fa1551a8ac1c9c51ce89bc11c7fbb6a9c713b2c33a98531e12"  # pragma: allowlist secret
URL = (
    "https://huggingface.co/datasets/google-research-datasets/nq_open/resolve/"
    + REVISION
    + "/nq_open/validation-00000-of-00001.parquet"
)


def load(path):
    with duckdb.connect() as connection:
        return [
            {
                "id": f"nq_open:validation:{i}",
                "query": query,
                "answers": answers,
                "query_origin": "GOOGLE_SEARCH_LOG_ANONYMIZED_AGGREGATED",
                "document_id": None,
                "qrel": None,
                "question_timestamp": None,
                "upstream_split": "validation",
            }
            for i, (query, answers) in enumerate(
                connection.execute(
                    "SELECT question, answer FROM read_parquet(?)", [str(path)]
                ).fetchall()
            )
        ]


def main():
    cli = argparse.ArgumentParser(description=__doc__)
    cli.add_argument("output", type=Path)
    args = cli.parse_args()
    args.output.mkdir(parents=True, exist_ok=True)
    payload = args.output / "nq-open-validation.parquet"
    if payload.is_file():
        data = payload.read_bytes()
    else:
        response = httpx.get(URL, follow_redirects=True, timeout=35)
        response.raise_for_status()
        data = response.content
    if len(data) != 213603 or sha256(data).hexdigest() != PARQUET_SHA256:
        raise ValueError("pinned upstream snapshot integrity mismatch")
    if not payload.is_file():
        with payload.open("xb") as handle:
            handle.write(data)
    rows = load(payload)
    if len(rows) != 3610 or any(not r["query"] or not r["answers"] for r in rows):
        raise ValueError("unexpected published validation records")
    with (args.output / "nq-open-queries.jsonl").open("w", encoding="utf8") as handle:
        for row in rows:
            handle.write(json.dumps(row, ensure_ascii=False) + "\n")
    receipt = {
        "work_package": "BUILD-122",
        "source_url": URL,
        "license": "CC-BY-SA-3.0",
        "sha256": PARQUET_SHA256,
        "records": len(rows),
        "distinct_question_strings": len({r["query"].strip().casefold() for r in rows}),
        "document_count": 0,
        "qrel_count": 0,
        "source_language": "en",
        "pub_timestamp": None,
        "confirmed_user_query_origin": "ANONYMIZED_AND_AGGREGATED_GOOGLE_SEARCH",
        "evaluation_scope": "CLOSED_BOOK_ANSWER_LABELS_NO_DOCUMENT_EVIDENCE",
    }
    (args.output / "nq-open-build122.json").write_text(
        json.dumps(receipt, indent=2) + "\n", encoding="utf8"
    )
    print(receipt["records"])


if __name__ == "__main__":
    main()
