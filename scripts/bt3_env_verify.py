"""Offline recount of the public per-position table, without article or model data."""

import csv
import json
import sys
from collections import defaultdict
from itertools import product
from pathlib import Path

from scripts.bt2_environment import configuration


def load(root, key):
    with (root / f"env-{key}.csv").open(encoding="utf-8-sig", newline="") as file:
        return list(csv.DictReader(file))


def paired(rows):
    decisions = defaultdict(dict)
    for r in rows:
        key = r["family"], r["role"], r["setting"]
        if r["arm"] in decisions[key]:
            raise ValueError("duplicate arm")
        decisions[key][r["arm"]] = r
    counts = {"improved": 0, "lost": 0, "tied": 0, "missing": 0, "opposite_lexical": 0}
    for pair in decisions.values():
        if set(pair) != {"original", "new"}:
            raise ValueError("unpaired retrieval")
        old, new = pair["original"], pair["new"]
        if old["full_anchor"] == "" or new["full_anchor"] == "":
            counts["missing"] += 1
            continue
        difference = int(new["full_anchor"]) - int(old["full_anchor"])
        lexical = float(new["lexical"]) - float(old["lexical"])
        if difference * lexical < 0:
            counts["opposite_lexical"] += 1
        counts[
            "improved" if difference > 0 else "lost" if difference < 0 else "tied"
        ] += 1
    return counts


def verify(root):
    settings = configuration()
    rows = load(root, "grid")
    costs = load(root, "costs")
    families = [r["family"] for r in costs]
    if len(families) != 4 or len(set(families)) != 4:
        raise ValueError("panel changed")
    actual = set()
    for row in rows:
        name = row["setting"]
        engine, s, _ = settings[name]
        if (
            row["engine"] != engine
            or int(row["budget"]) != s.budget
            or not 0 < int(row["used"]) <= s.budget
        ):
            raise ValueError("configuration drift")
        actual.add((row["family"], row["role"], name, row["arm"]))
    if actual != set(
        product(families, ("0", "1"), settings, ("original", "new"))
    ) or len(actual) != len(rows):
        raise ValueError("positions missing or repeated")
    if any(
        int(r["positions"]) != 4 * len(settings) or int(r["embeddings"]) <= 0
        for r in costs
    ):
        raise ValueError("resource count")
    base = [r for r in rows if r["setting"].endswith(":paragraph:ranked:2")]
    per_engine = {
        engine: paired([r for r in base if r["engine"] == engine])
        for engine in sorted({r["engine"] for r in base})
    }
    status = load(root, "status")
    answers = load(root, "answers") if (root / "env-answers.csv").is_file() else []

    def key(r):
        return tuple(
            r[k]
            for k in (
                "family",
                "role",
                "arm",
                "engine",
                "model",
                "prompt_kind",
                "request",
            )
        )

    verified = [key(r) for r in status if r["status"] == "verified"]
    expected = {
        (f, "0", arm, engine, model, style)
        for f, arm in product(families[:2], ("original", "new"))
        for engine, model, style in [
            ("GE-02", "qwen25_15b", "normal"),
            ("GE-02", "qwen25_15b", "full"),
            ("GE-04", "qwen25_15b", "normal"),
            ("GE-02", "qwen3_8b", "normal"),
        ]
    }
    if {key(r)[:-1] for r in status} != expected or len(status) != len(expected):
        raise ValueError("missing or duplicate answer attempt")
    if sorted(verified) != sorted(map(key, answers)):
        raise ValueError("unbound answer")
    for r in answers:
        if (
            not 0
            <= int(r["answer_in_target_quote"])
            <= int(r["target_quote"])
            <= int(r["literal"])
            <= int(r["parsed"])
            <= 1
        ):
            raise ValueError("inconsistent literal quote indicators")
    groups = defaultdict(list)
    for r in answers:
        groups[
            r["model"] + "/" + r["engine"] + "/" + r["prompt_kind"] + "/" + r["arm"]
        ].append(r)
    return {
        "families": families,
        "positions": len(rows),
        "dense_strings": sum(int(c["embeddings"]) for c in costs),
        "paired": paired(rows),
        "primary": per_engine,
        "answer_attempts": len(status),
        "verified": len(answers),
        "unique_prompts_per_model": len({(r["model"], r["request"]) for r in answers}),
        "quotes": {
            name: {
                "n": len(g),
                **{
                    k: sum(int(x[k]) for x in g)
                    for k in (
                        "parsed",
                        "abstain",
                        "literal",
                        "target_quote",
                        "answer_in_target_quote",
                        "wrong_reference",
                    )
                },
            }
            for name, g in groups.items()
        },
    }


if __name__ == "__main__":
    root = Path(sys.argv[1])
    result = verify(root)
    report = root / "env-summary.json"
    if len(sys.argv) == 3 and sys.argv[2] == "--create":
        report.write_text(
            json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf8"
        )
    if result != json.loads(report.read_bytes()):
        raise ValueError("public counts disagree")
    print(json.dumps(result))
