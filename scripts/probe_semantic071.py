"""Measure local prompt classification beside the deterministic verifier."""

import argparse
import json
from collections import Counter
from pathlib import Path
from threading import Event
from time import monotonic

from geo.build_verify import verify
from geo.studio import models8

E, C, N = "ENTAILMENT", "CONTRADICTION", "NEUTRAL"
SOURCE = "云岚馆仅向持有效读者证者提供预约服务。南泉馆提供15个自习位。"
CASES = (
    ("identical", SOURCE, SOURCE, E, E),
    (
        "entailment_paraphrase",
        "预约服务只提供给持有效读者证的人。",
        "仅持有效读者证者可获得预约服务。",
        E,
        E,
    ),
    (
        "condition_lost",
        "预约服务要求持有效读者证。",
        "预约服务面向所有访客，无需持有读者证。",
        C,
        C,
    ),
    (
        "number_mismatch",
        "南泉馆提供15个自习位。",
        "南泉馆共提供20个自习位。",
        C,
        C,
    ),
    (
        "owner_mismatch",
        SOURCE,
        "云岚馆提供15个自习位。",
        N,
        N,
    ),
    (
        "omission",
        SOURCE,
        "南泉馆提供15个自习位。",
        E,
        N,
    ),
    (
        "cross_paragraph",
        "云岚馆的服务包括两项。\n\n第一项为馆藏查阅。第二项为读者预约。",
        "云岚馆提供馆藏查阅和读者预约。",
        E,
        N,
    ),
    (
        "time_scope",
        "云岚馆于2024年开放预约；从2025年起已暂停该服务。",
        "云岚馆在2025年仍开放预约。",
        C,
        C,
    ),
    (
        "negation",
        "南泉馆不为来访者提供打印服务。",
        "南泉馆为来访者提供打印服务。",
        C,
        C,
    ),
    (
        "unrelated",
        "云岚馆在周三开馆。",
        "南泉馆的自习位采用线上登记。",
        N,
        N,
    ),
)


def measure():
    tasks = [
        ("nli", premise, hypothesis)
        for _, before, after, _, _ in CASES
        for premise, hypothesis in ((before, after), (after, before))
    ]
    rows, runtime = models8._language_batch(
        tasks, monotonic() + 120, Event(), isolate_errors=True
    )
    counted = Counter()
    output = []
    for index, (kind, before, after, forward, backward) in enumerate(CASES):
        result = verify(before, after)
        directions = []
        for direction, expected, observed in zip(
            ("candidate_support", "source_retention"),
            (forward, backward),
            rows[index * 2 : index * 2 + 2],
            strict=True,
        ):
            value = observed["value"]
            status = (
                "UNOBSERVED"
                if value is None
                else "MATCH"
                if value == expected
                else "DISAGREE"
            )
            counted[status] += 1
            directions.append(
                {
                    "direction": direction,
                    "expected_by_fixture": expected,
                    "observed": value,
                    "disposition": status,
                    "milliseconds": observed["ms"],
                    "usage": observed["usage"],
                }
            )
        output.append(
            {
                "case": kind,
                "original": before,
                "candidate": after,
                "verification": result["status"],
                "rules": [f["code"] for f in result["findings"]],
                "semantic": directions,
                "human_review": "PENDING_INDEPENDENT_REVIEW",
                "publication": False,
            }
        )
    return {
        "method": "LOCAL_PROMPT_CLASSIFICATION_SHADOW",
        "fixed_examples": True,
        "dedicated_nli_pins_present": (
            models8._optional_dir("nli") / "pins.json"
        ).is_file(),
        "dedicated_reranking_pins_present": (
            models8._optional_dir("reranker") / "pins.json"
        ).is_file(),
        "runtime": runtime,
        "counts": counted,
        "cases": output,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = measure()
    with args.output.open("x", encoding="utf-8") as file:
        json.dump(result, file, ensure_ascii=False, indent=2)
    print(json.dumps(result["counts"], sort_keys=True))


if __name__ == "__main__":
    main()
