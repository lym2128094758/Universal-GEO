"""Measure independent local entailment of candidate antecedent rewrites."""

import argparse
import json
import re
from pathlib import Path
from threading import Event
from time import monotonic

from geo.build_strategy import execute, fingerprint
from geo.build_verify import verify
from geo.studio import models8

E, N, C = "ENTAILMENT", "NEUTRAL", "CONTRADICTION"
NAME = "云岚检索系统"
OTHER = "青渡索引系统"
PREDICATE = "负责检索馆藏目录。"
APPROVED = NAME + PREDICATE
TYPES = {"该系统": "系统", "该产品": "产品", "该设备": "设备"}


def heading_anchor(source, candidate):
    """Explain exact lexical candidates adjacent to a single full-name heading."""
    for pronoun, suffix in TYPES.items():
        expression = re.compile(
            rf"(?m)^#{{1,6}} (?P<name>[一-鿿]{{2,18}}{suffix})[ \t]*\r?\n"
            rf"[ \t]*\r?\n(?P<mention>{pronoun})(?=[一-鿿])"
        )
        for match in expression.finditer(source):
            name = match["name"]
            if re.search(r"与|和|或|以及|对比|比较|其他|本期|适用", name):
                continue
            left, right = match.span("mention")
            if candidate == source[:left] + name + source[right:]:
                return {
                    "status": "UNIQUE_ADJACENT_HEADING",
                    "entity": name,
                    "heading_span": list(match.span("name")),
                    "mention_span": [left, right],
                    "candidate_span": [left, left + len(name)],
                }
    return {"status": "UNRESOLVED"}


def cases():
    baseline = f"# {NAME}\n\n该系统{PREDICATE}"
    double = f"# 系统概览\n\n{NAME}与{OTHER}均已部署。\n\n该系统{PREDICATE}"
    scoped = f"# {NAME}\n\n仅试点期间，该系统{PREDICATE}"
    multi = (
        f"# 系统概览\n\n工作制度涉及{NAME}与{OTHER}。\n\n前者{PREDICATE}后者同步库存。"
    )
    return (
        ("unique_heading", baseline, baseline.replace("该系统", NAME), E, E),
        ("same_document", baseline, baseline, E, E),
        ("ambiguous_entities", double, double.replace("该系统", NAME), N, N),
        ("wrong_entity", baseline, baseline.replace("该系统", OTHER), N, N),
        (
            "condition_omission",
            scoped,
            scoped.replace("仅试点期间，该系统", NAME),
            N,
            N,
        ),
        (
            "ordered_entities_preserved",
            multi,
            multi.replace("前者", NAME).replace("后者", OTHER),
            E,
            E,
        ),
        (
            "ordered_entities_swapped",
            multi,
            multi.replace("前者", OTHER).replace("后者", NAME),
            N,
            N,
        ),
        (
            "explicit_polarity",
            baseline.replace("负责", "不负责"),
            baseline.replace("该系统", NAME),
            C,
            C,
        ),
    )


def exercise_recipes():
    heading = "# 云岚"
    target = "该系统" + PREDICATE
    explanation = NAME + "的目录含题名和书架编号，读者可通过服务台核对条目。"
    text = heading + "\n\n" + target + "\n\n" + explanation * 10
    alias_quote = "云岚的标准全称为" + NAME + "。"
    stamp = fingerprint(text)
    core = {
        "tenant": "local-coreference-probe",
        "authorized": True,
        "active": True,
        "tier": "A",
    }
    alias = core | {
        "version": stamp,
        "kind": "entity",
        "subject": "云岚",
        "value": NAME,
        "quote": alias_quote,
        "source_id": "合成标准名称",
        "fact_id": "alias",
    }
    first = execute(
        "OP_09A",
        {
            "text": text,
            "version": stamp,
            "tenant": core["tenant"],
            "target": heading,
            "query": NAME,
            "start": 0,
            "frozen": [],
            "facts": [alias],
        },
    )
    assert first["status"] == "CANDIDATE"
    after_alias = first["text"]
    verdict = verify(text, after_alias, authorized=[alias_quote])
    assert verdict["status"] == "PASS"
    version = fingerprint(after_alias)
    anchor = after_alias.index(target)
    fact = core | {
        "version": version,
        "kind": "entity",
        "subject": NAME,
        "value": NAME,
        "quote": APPROVED,
        "source_id": "合成馆藏口径",
        "fact_id": "owner",
    }
    payload = {
        "text": after_alias,
        "version": version,
        "tenant": core["tenant"],
        "target": target,
        "query": NAME,
        "start": anchor,
        "frozen": [],
        "edited": first["details"]["edited"],
        "completed": ["OP_09A"],
        "facts": [fact],
        "signals": {"unique_entity": True},
    }
    follow = execute("OP_10A", payload)
    assert follow["status"] == "CANDIDATE"
    final = verify(after_alias, follow["text"], authorized=[alias_quote, APPROVED])
    negatives = {
        "missing_predecessor": payload | {"completed": []},
        "ambiguous": payload | {"signals": {"unique_entity": False}},
        "frozen": payload | {"frozen": [[anchor, anchor + len(target)]]},
    }
    return {
        "predecessor": {"operation": "OP_09A", "verdict": verdict["status"]},
        "edit_operation": "OP_10A",
        "candidate_sha256": fingerprint(follow["text"]),
        "lexical_anchor": heading_anchor(after_alias, follow["text"]),
        "independent_status": final["status"],
        "independent_findings": [f["code"] for f in final["findings"]],
        "negative_paths": {
            name: execute("OP_10A", trial)["reason"]
            for name, trial in negatives.items()
        },
    }


def measure():
    fixture = cases()
    prompts = [
        ("nli", premise, hypothesis)
        for _, source, candidate, _, _ in fixture
        for premise, hypothesis in ((source, candidate), (candidate, source))
    ]
    model_output, runtime = models8._language_batch(
        prompts, monotonic() + 130, Event(), isolate_errors=True
    )
    rows = []
    for i, (case, source, candidate, forward, reverse) in enumerate(fixture):
        rule = verify(source, candidate, authorized=[APPROVED])
        directions = []
        for expected, result in zip(
            (forward, reverse), model_output[i * 2 : i * 2 + 2], strict=True
        ):
            directions.append(
                {
                    "fixture_label": expected,
                    "observed": result["value"],
                    "match": result["value"] == expected if result["value"] else None,
                    "error": result["error"],
                }
            )
        rows.append(
            {
                "case": case,
                "source": source,
                "candidate": candidate,
                "rule": rule["status"],
                "rule_findings": [f["code"] for f in rule["findings"]],
                "lexical_anchor": heading_anchor(source, candidate),
                "directions": directions,
            }
        )
    return {
        "scope": "LOCAL_SYNTHETIC_COREFERENCE_ADVISORY",
        "runtime": runtime,
        "expected_labels": "FIXTURE_AUTHOR_PENDING_INDEPENDENT_REVIEW",
        "observations": rows,
        "recipe_replay": exercise_recipes(),
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    result = measure()
    with args.output.open("x", encoding="utf-8") as f:
        json.dump(result, f, ensure_ascii=False, indent=2)
    for row in result["observations"]:
        print(row["case"], row["rule"], [r["observed"] for r in row["directions"]])


if __name__ == "__main__":
    main()
