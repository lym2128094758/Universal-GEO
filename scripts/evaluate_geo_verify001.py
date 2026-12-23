"""Frozen synthetic evaluation and minimal local-only evidence inventory."""

import argparse
import json
import tracemalloc
from collections import Counter, defaultdict
from hashlib import sha256
from pathlib import Path
from time import perf_counter, process_time
from uuid import UUID

from geo.document_processing.ir import parse_document
from geo.verification.exec001_semantic_audit import summary_findings
from geo.verification.independent_shadow import ClaimExtractor, audit

DATA = Path("configs/benchmark/geo_verify001_frozen.jsonl")
ID = UUID(int=1)


def _parse(text):
    return parse_document(
        text.encode(),
        "markdown",
        version_id=ID,
        tenant_id=ID,
        source_uri="SYNTHETIC:VERIFY001",
        parser_version="wp08-ir-3",
    )


def baseline(row):
    # Existing R3 applies to an inserted structured summary. Translate the same
    # changed primary clause into that distinct input contract and retain its scope.
    source = row["source"] + "\n\n白池窗口提供纸质登记。石原管理室保留回执。"
    claim = [
        line
        for line in row["candidate"].splitlines()
        if line and not line.startswith("#")
    ][-1]
    candidate = (
        source
        + f"\n\n**摘要：** ①{claim} ②白池窗口提供纸质登记。 ③石原管理室保留回执。"
    )
    return (
        "BLOCKED"
        if summary_findings(source.encode(), _parse(source), _parse(candidate))
        else "PASS"
    )


def evaluate(output):
    raw = DATA.read_bytes().replace(b"\r\n", b"\n")
    samples = [json.loads(line) for line in raw.splitlines()]
    output.mkdir(parents=True, exist_ok=True)
    tracemalloc.start()
    start, cpu = perf_counter(), process_time()
    trace = []
    for row in samples:
        before, after = row["source"].encode(), row["candidate"].encode()
        a = baseline(row)
        b = audit(before, after, check_scope=False)
        e = audit(before, after)
        # A is a guarded, summary-shaped projection. Combining on that domain is descriptive.
        d = "BLOCKED" if a == "BLOCKED" else b["status"]
        trace.append(
            row
            | {
                "A": a,
                "B": b["status"],
                "C": "NOT_RUN",
                "D": d,
                "E": e["status"],
                "details": e["findings"],
            }
        )
    _, peak = tracemalloc.get_traced_memory()
    tracemalloc.stop()
    groups = defaultdict(Counter)
    for row in trace:
        for by in ("split", "industry", "kind"):
            for arm in "ABCDE":
                groups[(by, row[by], arm)][
                    f"{'danger' if row['risky'] else 'safe'}:{row[arm]}"
                ] += 1
    result = {
        "dataset_sha256": sha256(raw).hexdigest(),
        "n": len(trace),
        "elapsed_s": perf_counter() - start,
        "cpu_s": process_time() - cpu,
        "python_peak_bytes": peak,
        "baseline_scope": "R3 summary-only projection; changed conclusion is separately presented as a summary.",
        "holdout_limit": "Distinct entities and sector IDs, reused synthetic mutation families.",
        "nli": "NOT_RUN",
        "matrices": [
            {"group": by, "value": k, "arm": arm, "matrix": dict(counts)}
            for (by, k, arm), counts in groups.items()
        ],
    }

    def put(name, value):
        (output / name).write_text(
            json.dumps(value, ensure_ascii=False, indent=2), encoding="utf8"
        )

    put("metrics.json", result)
    put("full-cases.json", trace)
    put(
        "blind-input.json",
        [
            {
                k: v
                for k, v in row.items()
                if k not in {"risky", "kind", "template", "label_origin"}
            }
            for row in samples
            if row["split"] == "holdout"
        ],
    )
    put(
        "answer-key.json",
        [
            {k: row[k] for k in ("id", "risky", "kind", "label_origin")}
            for row in samples
            if row["split"] == "holdout"
        ],
    )


def inventory(source: Path, output: Path):
    raw = source.read_bytes()
    claims = ClaimExtractor().extract(raw)
    result = {
        "original_sha256": sha256(raw).hexdigest(),
        "claims": len(claims),
        "observations": [
            {
                "range": [x.start, x.end],
                "numbers": len(x.quantities),
                "subject_relation_identified": bool(x.owner and x.relation),
                "heading_scope_identified": bool(x.context),
                "authorization": "ORIGINAL_ASSERTION_ONLY",
            }
            for x in claims
        ],
    }
    output.parent.mkdir(parents=True, exist_ok=True)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf8")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("--local-article", type=Path)
    args = parser.parse_args()
    if args.local_article:
        inventory(args.local_article, args.output)
    else:
        evaluate(args.output)
