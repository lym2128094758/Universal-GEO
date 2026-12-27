"""Freeze held-out inputs and compare two local generation contracts without writes."""

import argparse
import json
from collections import Counter
from pathlib import Path
from threading import Event
from time import monotonic

import httpx

from geo.build_strategy import fingerprint
from geo.build_verify.nli import OfflineNLI
from geo.generation.quality import diagnose as compare_quality
from geo.studio import core_rewrite, models8
from geo.studio.intelligence import diagnose
from geo.studio.opportunities import opportunities
from scripts.geo_research_runner import store


def read(path):
    return json.loads(path.read_text(encoding="utf8"))


def main():
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("nli", type=Path)
    p.add_argument("--run", action="store_true")
    p.add_argument("--aggregate", type=Path)
    args = p.parse_args()
    out = args.root / "BUILD-176"
    out.mkdir(exist_ok=True)
    docs = {
        row["family"]: row
        for row in read(args.root / "BUILD-187/natural-corpus-private-local.json")
    }
    qrows = read(args.root / "BUILD-189/original-only-annotations-private-local.json")
    by_doc = {}
    for row in sorted(qrows, key=lambda q: fingerprint(q["family"] + "/" + q["text"])):
        if row["split"] == "held_out":
            by_doc.setdefault(row["family"], row)
    assignments = []
    distribution = Counter()
    for key, q in by_doc.items():
        doc = docs[key]
        article, query = doc["research_text"], q["text"]
        if not 1000 <= len(article) <= 18000:
            continue
        diag = diagnose(article, [query], extended=True)
        choices = opportunities(diag)
        plan = core_rewrite.semantic_plan(article, "markdown", [query], choices, [])
        picked = plan["picked"]
        distribution[(doc["sector"], bool(picked))] += 1
        if picked and not any(r["topic"] == doc["sector"] for r in assignments):
            assignments.append(
                {
                    "family": key,
                    "topic": doc["sector"],
                    "source_sha256": fingerprint(article),
                    "query": query,
                    "span": list(picked["editable_scope"]),
                    "opportunity": picked["problem_type"],
                }
            )
    assignment_path = out / "assignments-private-local.json"
    if assignment_path.exists() and read(assignment_path) != assignments:
        raise ValueError("held-out assignment changed")
    store(assignment_path, assignments)
    counts = {
        "eligible_article_by_topic": {
            topic: n for (topic, ok), n in distribution.items() if ok
        },
        "evaluated_before_model": sum(distribution.values()),
        "eligible_before_model": sum(n for (_, ok), n in distribution.items() if ok),
        "frozen_assigned_families": len(assignments),
    }
    print(json.dumps(counts), flush=True)
    if not args.run or not assignments:
        return
    target = out / "semantic-private-local.json"
    ledger = read(target) if target.exists() else {}
    versions = {r["backend"]["version"] for r in ledger.values()}
    if len(versions) > 1:
        raise ValueError("study contains multiple model versions")
    workload = []
    for row in assignments:
        doc = docs[row["family"]]["research_text"]
        query = row["query"]
        findings = opportunities(diagnose(doc, [query], extended=True))
        plan = core_rewrite.semantic_plan(doc, "markdown", [query], findings, [])
        picked = plan["picked"]
        if (
            not picked
            or plan["source_sha256"] != row["source_sha256"]
            or list(picked["editable_scope"]) != row["span"]
            or picked["problem_type"] != row["opportunity"]
        ):
            raise ValueError("semantic slot changed after assignment")
        for label, contract in (("R1", None), ("R2", core_rewrite.ANCHORED_CONTRACT)):
            key = row["family"] + "/" + label
            if key in ledger:
                receipt = ledger[key]
                if receipt.get("original") != doc or receipt.get(
                    "prompt"
                ) != core_rewrite.prompt(doc, [query], plan, contract=contract):
                    raise ValueError(
                        "cached receipt does not bind to frozen study input"
                    )
            workload.append((key, doc, query, plan, contract))
    if not set(ledger) <= {r[0] for r in workload}:
        raise ValueError("study contains unrelated receipts")
    pending = [r for r in workload if r[0] not in ledger]
    errors = {}
    if pending:
        nli = OfflineNLI(args.nli, batch_size=2)
        with models8._local_chat_session(
            monotonic() + 1200, Event(), context_size=4096
        ) as (client, backend):
            if versions and versions != {backend["version"]}:
                raise ValueError("resume requires the previous backend version")
            for key, doc, query, plan, contract in pending:
                try:
                    receipt = core_rewrite.execute(
                        doc,
                        "markdown",
                        [query],
                        [],
                        plan,
                        local_model=client,
                        backend=backend,
                        contract=contract,
                        independent_nli=nli,
                    )
                except httpx.HTTPError as error:
                    errors[key] = type(error).__name__
                    store(out / "retryable-private-local.json", errors)
                    continue
                ledger[key] = receipt
                store(target, ledger)
                print(len(ledger), key.rsplit("/", 1)[1], receipt["status"], flush=True)
    quality = []
    for receipt in ledger.values():
        if receipt.get("candidate") is not None:
            quality.append(compare_quality(receipt["original"], receipt["candidate"]))
    counts.update(
        paired_model_receipts=len(ledger),
        R1_verdicts=dict(
            Counter(r["status"] for k, r in ledger.items() if k.endswith("/R1"))
        ),
        R2_verdicts=dict(
            Counter(r["status"] for k, r in ledger.items() if k.endswith("/R2"))
        ),
        true_changed_drafts=len(quality),
        structural_quality_diagnostics={
            "changed_drafts": len(quality),
            "with_new_exact_repetition": sum(bool(r["new_repeated"]) for r in quality),
            "with_net_length_increase": sum(r["length_delta"] > 0 for r in quality),
            "blind_quality_scores": None,
        },
        retryable_transport_errors=len(errors),
        formal_saves=0,
        published=0,
        independently_reviewed_by_human=0,
    )
    store(out / "aggregate.json", counts)
    if args.aggregate:
        store(args.aggregate, counts)
    print(json.dumps(counts), flush=True)


if __name__ == "__main__":
    main()
