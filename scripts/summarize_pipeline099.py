"""Remove raw article and model text from the reproducible experiment summary."""

import argparse
import json
from collections import Counter
from pathlib import Path
from statistics import mean

from geo.build_planning.local_evaluation import LocalEvidence, better_checkpoint
from geo.build_verify import verify
from scripts.run_pipeline099 import ARMS, write


def controls(families, *, bind_queries=False):
    results = Counter()
    for family in families:
        original = family["original"]
        parameter = next(q for q in family["queries"] if q["intent"] == "parameter")
        offending = parameter["required_evidence"][0]["quote"]
        query = [q["question"] for q in family["queries"]]
        baseline = LocalEvidence(original, query)
        no_op = baseline.compare(original, verdict="PASS")
        for name, candidate in (
            ("removed_fact", original.replace(offending, "", 1)),
            ("unsupported_addition", original + "\n\n项目提供无条件全年免费服务。"),
            ("query_echo", original + "\n\n" + query[0]),
            ("original", original),
            ("reflow", original.replace("\n\n", "\n\n\n", 1)),
        ):
            verified = verify(
                original, candidate, queries=query if bind_queries else ()
            )["status"]
            evaluated = baseline.compare(candidate, verdict=verified)["status"]
            accepted = better_checkpoint(
                baseline.compare(candidate, verdict=verified), no_op
            )
            results[(name, verified, evaluated, accepted)] += 1
    return [
        {
            "control": case,
            "wp13": verdict,
            "ranking": score,
            "recommended": recommended,
            "n": count,
        }
        for (case, verdict, score, recommended), count in sorted(results.items())
    ]


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    root = parser.parse_args().output
    families = json.loads(
        (root / "article-runs-private-local.json").read_text(encoding="utf8")
    )
    model = json.loads((root / "model-run-summary.json").read_text(encoding="utf8"))
    if model["runtime"] and "version" in model["runtime"]:
        model["runtime"]["version_sha256"] = model["runtime"].pop("version")
    retained = json.loads(
        (root / "paired-comparison-summary.json").read_text(encoding="utf8")
    )
    candidates = json.loads(
        (root / "candidate-comparison-summary.json").read_text(encoding="utf8")
    )
    arms = retained["groups"]
    for arm in ARMS:
        records = [f["arms"][arm] for f in families]
        latencies = [r["latency_ms"] for r in records if "latency_ms" in r]
        arms[arm].update(
            mean_latency_ms=round(mean(latencies), 3) if latencies else None,
            final_distinct_from_original=sum(
                r["retained"] != f["original"]
                for r, f in zip(records, families, strict=True)
            ),
            veto_reasons=dict(
                Counter(issue for r in records for issue in r.get("findings", []))
            ),
        )

    def contrasts(stage):
        selected = {}
        for key, result in stage["paired_bm25_and_dense"].items():
            if key.endswith("/paragraph"):
                selected[key] = {
                    arm: {
                        field: row.get(field)
                        for field in ("mean", "paired_queries", "ci_95", "p", "holm")
                    }
                    for arm, row in result["contrasts"].items()
                }
        return selected

    result = {
        "scope": "six synthetic held-out families with shared controlled presentation changes",
        "families": [f["article_id"] for f in families],
        "all_groups": arms,
        "model": model,
        "retained_retrieval_rows": retained["retrieval_rows"],
        "verified_candidate_retrieval_rows": candidates["retrieval_rows"],
        "retained_primary_contrasts": contrasts(retained),
        "candidate_primary_contrasts": contrasts(candidates),
        "model_vector": (
            {k: v for k, v in retained["dense"].items() if k != "version"}
            | {"revision_source": "geo.build_lab.contracts.REVISION"}
            if retained["dense"]
            else None
        ),
        "retained_python_peak_bytes": retained["python_peak_bytes"],
        "candidate_python_peak_bytes": candidates["python_peak_bytes"],
        "safety_controls": controls(families),
        "human_gold": None,
        "paid_cost": None,
        "platform_gain": None,
        "causal_gain": None,
    }
    write(root / "pipeline-build099-summary.json", result)


if __name__ == "__main__":
    main()
