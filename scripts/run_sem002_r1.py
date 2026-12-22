"""Reproduce a fixed-candidate paired evaluation against the pre-fix Git blob."""

import argparse
import json
import subprocess
import sys
from collections import Counter
from dataclasses import asdict
from pathlib import Path
from types import ModuleType
from uuid import NAMESPACE_URL, UUID, uuid5

from geo.benchmark.sem002_corpus import corpus
from geo.benchmark.sem002_r1_corpus import ASSET, challenge
from geo.document_processing.ir import parse_document
from geo.experiments import sentence_evidence as new

BASE = "eace07096609401d163d12ffc4678aeeb5279561"


def preserved_module():
    name = "geo_sem002_preserved_source"
    before = ModuleType(name)
    sys.modules[name] = before
    source = subprocess.check_output(
        ["git", "show", f"{BASE}:src/geo/experiments/sentence_evidence.py"]
    )
    exec(compile(source, "sem002_original.py", "exec"), before.__dict__)  # noqa: S102 - fixed first-party Git blob
    return before


def paired(rows):
    previous = preserved_module()
    cache = {}
    results = []
    for row in rows:
        family = row["family"]
        text = row["text"]
        if text not in cache:
            raw = text.encode()
            ir = parse_document(
                raw,
                "markdown",
                version_id=uuid5(NAMESPACE_URL, family),
                tenant_id=UUID(int=12),
                source_uri="synthetic:sem002-r1",
                parser_version="wp08-ir-3",
            )
            cache[text] = (
                previous.extract(raw, ir),
                new.extract(raw, ir),
                tuple(b.block_id for b in ir.blocks),
            )
        old, fresh, blocks = cache[text]
        query = row["query"]
        a = previous.assess(query, old, blocks)
        b = new.assess(
            query,
            fresh,
            blocks,
            approved_aliases=row.get("approved_aliases"),
            context_subject=row.get("trusted_context_subject"),
        )
        ids = {
            key
            for question in b.subquestions
            for key in (*question.support_ids, *question.contradiction_ids)
        }
        support = [asdict(e) for e in fresh if e.evidence_id in ids]
        results.append(
            {
                **row,
                "before": asdict(a),
                "after": asdict(b),
                "support": support,
                "fall_back_used": any(
                    "FALLBACK" in question.reason for question in b.subquestions
                ),
            }
        )
    return results


def metrics(results):
    def ratio(n, d):
        return n / d if d else None

    tp = fp = fn = correct_subjects = subject_total = 0
    for row in results:
        if "gold_subject" not in row:
            continue
        expected = row["gold_subject"]
        actual = {part["query_subject"] for part in row["after"]["subquestions"]}
        subject_total += 1
        correct_subjects += actual == {expected}
        positives = row["gold_status"] in {"SUPPORTED", "CONTRADICTED"}
        own_bound = bool(row["support"]) and all(
            x["subject"] == expected for x in row["support"]
        )
        tp += positives and own_bound
        fp += bool(row["support"]) and (not own_bound or not positives)
        fn += positives and not own_bound
    groups = {}
    for kind in sorted({row["category"] for row in results if "category" in row}):
        group = [r for r in results if r["category"] == kind]
        groups[kind] = {
            "n": len(group),
            "accept_before": sum(r["before"]["status"] == "SUPPORTED" for r in group),
            "accept_after": sum(r["after"]["status"] == "SUPPORTED" for r in group),
            "supported_when_not_expected": sum(
                r["after"]["status"] == "SUPPORTED" and r["gold_status"] != "SUPPORTED"
                for r in group
            ),
            "expected_positive_rejected": sum(
                r["after"]["status"] != "SUPPORTED" and r["gold_status"] == "SUPPORTED"
                for r in group
            ),
        }
    return {
        "count": len(results),
        "subject_resolution_accuracy": ratio(correct_subjects, subject_total),
        "subject_bound": {
            "tp": tp,
            "fp": fp,
            "fn": fn,
            "precision": ratio(tp, tp + fp),
            "recall": ratio(tp, tp + fn),
            "f1": ratio(2 * tp, 2 * tp + fp + fn),
        },
        "cases_by_kind": groups,
        "before_confusion": Counter(
            r["gold_status"] + "→" + r["before"]["status"] for r in results
        ),
        "after_confusion": Counter(
            r["gold_status"] + "→" + r["after"]["status"] for r in results
        ),
        "status_changed": sum(
            r["before"]["status"] != r["after"]["status"] for r in results
        ),
        "structure_fallback_misaccept": sum(
            r["fall_back_used"]
            and r["after"]["status"] == "SUPPORTED"
            and r["gold_status"] != "SUPPORTED"
            for r in results
        ),
    }


def dump(output, name, records, linewise=False):
    path = output / name
    path.parent.mkdir(parents=True, exist_ok=True)
    data = (
        "".join(json.dumps(r, ensure_ascii=False, default=str) + "\n" for r in records)
        if linewise
        else json.dumps(records, ensure_ascii=False, default=str, indent=2) + "\n"
    )
    path.write_text(data, encoding="utf-8")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--output", type=Path, required=True)
    out = parser.parse_args().output
    meta, fresh = challenge()
    assert meta["sha256"] == json.loads(
        ASSET.with_suffix(".lock.json").read_text(encoding="utf-8")
    )["sha256"].replace(" ", "")
    _, old = corpus()
    comparisons = paired(fresh)
    legacy = paired([row | {"gold_status": row["status"]} for row in old])
    dump(out, "05_原始120条回归/逐条前后结果.jsonl", legacy, True)
    dump(out, "06_主体绑定评测/对抗逐条前后结果.jsonl", comparisons, True)
    dump(
        out,
        "06_主体绑定评测/汇总指标.json",
        {
            "original120": metrics(legacy),
            "adversarial150": metrics(comparisons),
            **{
                phase: metrics([row for row in comparisons if row["split"] == phase])
                for phase in ("development", "holdout")
            },
        },
    )
    dump(
        out,
        "09_修复前后错误案例对照/错误与能力退化_含合成全文.json",
        [
            row
            for row in legacy + comparisons
            if row["before"]["status"] != row["after"]["status"]
            or row["after"]["status"] != row["gold_status"]
        ],
    )


if __name__ == "__main__":
    main()
