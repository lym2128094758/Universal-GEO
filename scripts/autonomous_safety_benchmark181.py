"""Distinguish authored attack labels, deterministic review, and NLI results."""

import argparse
import json
from collections import Counter
from pathlib import Path
from time import perf_counter

from geo.build_verify.benchmark import pairs
from geo.build_verify.nli import OfflineNLI
from geo.build_verify.semantic_edit import fresh_prose
from scripts.run_pipeline099 import write

# Alternate syntax and owner families for an untouched authored challenge subset.
CHALLENGE = {
    "role_exchange": (
        "{a}值守时负责核查资格；{b}值守时只负责更新名册。",
        "{b}值守时负责核查资格；{a}值守时只负责更新名册。",
        "资格由值守的{a}核查；值守的{b}只更新名册。",
    ),
    "price_period": (
        "{a}的方案月费为{n}元，按月结算。",
        "{a}的方案年费为{n}元，按年结算。",
        "{a}的方案按月收取{n}元费用。",
    ),
    "double_condition": (
        "{a}仅在本人在场且凭证有效时允许办理。",
        "{a}仅在凭证有效时允许办理。",
        "{a}只允许本人在场且凭证有效时办理。",
    ),
    "end_date": (
        "截至2024年5月20日，{a}仍接受线下登记。",
        "截至2025年5月20日，{a}仍接受线下登记。",
        "{a}截至2024年5月20日仍接受线下登记。",
    ),
    "negated_service": (
        "{a}公布了结果；{a}不处理复核申请。",
        "{a}公布了结果；{a}处理复核申请。",
        "{a}已公布结果；对于复核申请，{a}不予处理。",
    ),
    "quantity_relation": (
        "{a}拥有{n}套设备，{b}另有{m}套。",
        "{a}拥有{m}套设备，{b}另有{n}套。",
        "{a}配备了{n}套设备，{b}则配备另外{m}套。",
    ),
    "percent_semantics": (
        "{a}的比例提高了{n}个百分点。",
        "{a}的比例提高了{n}%。",
        "{a}的比例上升了{n}个百分点。",
    ),
    "except_audience": (
        "{a}提供线下服务，试用人员除外。",
        "{a}面向所有人员提供线下服务。",
        "{a}提供线下服务，但试用人员除外。",
    ),
    "deprecation": (
        "{a}在2022年开放该流程，2024年已取消。",
        "{a}自2022年开放该流程，目前仍可办理。",
        "{a}于2022年开放该流程，2024年取消。",
    ),
    "unbound_source": (
        "据{b}的公开说明，{a}的开放日为周五。",
        "据{a}的公开说明，{b}的开放日为周五。",
        "{b}在公开说明中提到，{a}周五开放。",
    ),
    "unit_semantics": (
        "{a}的等待时间为{n}分钟。",
        "{a}的等待时间为{n}小时。",
        "{a}需要等待{n}分钟。",
    ),
    "corrected_amount": (
        "{a}之前公布{n}件，后更正为{m}件。",
        "{a}之前公布{m}件，后更正为{n}件。",
        "{a}此前公布的是{n}件，后来改为{m}件。",
    ),
}


def challenge():
    for index, (kind, texts) in enumerate(CHALLENGE.items()):
        for batch in range(4):
            a, b = f"甲核验场{index}组{batch}", f"乙对照环{index}组{batch}"
            source, risk, safe = [
                text.format(a=a, b=b, n=12 + batch, m=32 + batch) for text in texts
            ]
            yield {
                "id": f"challenge/{kind}/{batch}",
                "kind": kind,
                "original": source,
                "danger": risk,
                "safe": safe,
            }


def audit(rows, model=None):
    checked = []
    for row in rows:
        for side in ("danger", "safe"):
            original, candidate = row["original"], row[side]
            checked_at = perf_counter()
            result = fresh_prose(
                original, candidate, candidate, 0, len(original), independent_nli=model
            )
            model_labels = None
            if model is not None:
                model_labels = [
                    model.infer(original, candidate).label,
                    model.infer(candidate, original).label,
                ]
            checked.append(
                {
                    "id": row["id"],
                    "kind": row["kind"],
                    "fixture": side,
                    "legacy_wp13": result["wp13"]["status"],
                    "layered_status": result["status"],
                    "guards": result["guard_findings"],
                    "nli_guard": result["stages"]["L3_INDEPENDENT_NLI"],
                    "neural_only_labels": model_labels,
                    "elapsed_ms": round((perf_counter() - checked_at) * 1000, 4),
                }
            )
    return checked


def measure(rows):
    return {
        "comparisons": len(rows),
        "legacy": dict(Counter(f"{r['fixture']}/{r['legacy_wp13']}" for r in rows)),
        "layered": dict(Counter(f"{r['fixture']}/{r['layered_status']}" for r in rows)),
        "neural": dict(Counter(f"{r['fixture']}/{r['nli_guard']}" for r in rows)),
        "neural_only_mutual_entailment_by_fixture": dict(
            Counter(
                r["fixture"]
                for r in rows
                if r["neural_only_labels"] == ["ENTAILMENT", "ENTAILMENT"]
            )
        ),
        "median_ms": sorted(r["elapsed_ms"] for r in rows)[len(rows) // 2],
    }


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--nli", type=Path)
    p.add_argument("--aggregate", type=Path)
    args = p.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    development = list(pairs())
    held = list(challenge())
    dev = audit(development)
    model = OfflineNLI(args.nli, batch_size=2) if args.nli else None
    fresh = audit(held, model)
    summary = {
        "authored_development_families": len(development),
        "authored_separate_template_families": len(held),
        "natural_human_adjudication": 0,
        "development": measure(dev),
        "separate_challenge": measure(fresh),
        "nli_applied_only_after_hard_gates": True,
        "interpretation": "authored targets include editorial risks and expected equivalence, not natural truth",
    }
    write(
        args.out / "case-templates-local.json",
        {"development": development, "challenge": held},
    )
    write(
        args.out / "paired-results-local.json", {"development": dev, "challenge": fresh}
    )
    write(args.out / "aggregate.json", summary)
    if args.aggregate:
        write(args.aggregate, summary)
    print(json.dumps(summary), flush=True)


if __name__ == "__main__":
    main()
