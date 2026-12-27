"""Reconcile local adjudications, immutable pair keys and paired localization scores."""

import argparse
from collections import Counter
from pathlib import Path

from geo.build_strategy import fingerprint
from geo.build_verify.semantic_edit import fresh_prose
from scripts.autonomous_section_replay221 import read
from scripts.geo_research_runner import digest, store


def recheck(receipt):
    patch = receipt["patch"]
    source = receipt["original"]
    start = len(source.encode()[: patch["original_byte_start"]].decode())
    end = len(source.encode()[: patch["original_byte_end"]].decode())
    if (
        source[start:end] != patch["before"]
        or source[:start] + patch["after"] + source[end:] != receipt["candidate"]
    ):
        raise ValueError("Invalid historical patch")
    return fresh_prose(source, receipt["candidate"], patch["after"], start, end)


def reconcile(root):
    labels = read(root / "BUILD-189/original-only-annotations-private-local.json")
    articles = {
        r["family"]: r["research_text"]
        for r in read(root / "BUILD-187/natural-corpus-private-local.json")
    }
    previous = read(root / "BUILD-176/semantic-private-local.json")
    anchored = read(root / "BUILD-180/anchored-rewrite-private-local.json")
    pair_keys = read(root / "BUILD-185/coordinator-key-private-local.json")
    results = {}
    for key, info in pair_keys.items():
        study, item = info["source_record"].split("/", 1)
        receipt = previous[item] if study == "BUILD-176" else anchored[item]["new"]
        if (
            fingerprint(receipt["original"]) != info["source_sha256"]
            or fingerprint(receipt["candidate"]) != info["candidate_sha256"]
        ):
            raise ValueError("Pair content changed")
        audit = recheck(receipt)
        results[key] = {
            "previous": receipt["status"],
            "surface": audit["edit_kind"],
            "current": audit["status"],
            "reason_codes": audit["guard_findings"],
        }
    out = root / "BUILD-221"
    baseline, scoped = [
        read(out / arm / "scores-private-local.json") for arm in ("baseline", "scoped")
    ]
    index = {}
    transitions = Counter()
    misses = Counter()
    for label, old, new in zip(labels, baseline, scoped, strict=True):
        family, text = label["family"], label["text"]
        if old["item"] != new["item"] or old["item"] != digest(
            {"family": family, "query": text, "sha": fingerprint(articles[family])}
        ):
            raise ValueError("Input mismatch between arms")
        a, b = label["answer_scope"]
        for row in (old, new):
            if (
                row["exact"] != (row["span"] == [a, b])
                or row["split"] != label["split"]
            ):
                raise ValueError("Label mismatch")
        index[(family, text)] = (old, new)
        transitions[f"{int(old['exact'])}_to_{int(new['exact'])}"] += 1
        if not new["exact"]:
            bucket = "over_budget" if b - a > 340 else "within_budget"
            side = (
                "abstain"
                if not new["span"]
                else "earlier"
                if new["span"][0] < a
                else "later"
            )
            misses[bucket + "_" + side] += 1
    frozen = read(root / "BUILD-176/assignments-private-local.json")
    paired = [index[(r["family"], r["query"])] for r in frozen]
    if any(
        row["span"] != old["span"] for row, (old, _) in zip(frozen, paired, strict=True)
    ):
        raise ValueError("Could not reproduce historical assignments")
    rerun = read(root / "BUILD-222/private-local/ledger.json")
    counts = Counter()
    for record in rerun["jobs"].values():
        if (
            record["status"] != "COMPLETED"
            or digest(record["result"]) != record["result_digest"]
        ):
            raise ValueError("Unverified generation record")
        if record["result"].get("candidate"):
            counts[recheck(record["result"])["status"]] += 1
    return {
        "historical_machine_review": results,
        "localization": {
            arm: read(out / arm / "aggregate.json") for arm in ("baseline", "scoped")
        },
        "transitions": dict(transitions),
        "misses": dict(misses),
        "historical_six": {
            "n": len(paired),
            "before": sum(a["exact"] for a, b in paired),
            "after": sum(b["exact"] for a, b in paired),
        },
        "scoped_generation": read(root / "BUILD-222/aggregate.json"),
        "rechecked_patches_without_nli": dict(counts),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("root", type=Path)
    args = parser.parse_args()
    store(args.root / "BUILD-221/reconciled.json", reconcile(args.root))
