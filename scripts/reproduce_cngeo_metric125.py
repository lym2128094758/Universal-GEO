"""Execute only reviewed, pinned CNGEO metric functions on synthetic controls."""

import argparse
import ast
import json
import math
import random
import re
import sys
from hashlib import sha256
from pathlib import Path
from typing import Any

FUNCTIONS = {
    "content_length",
    "split_sentences",
    "citation_numbers",
    "parse_answer_metrics",
    "percentile",
    "build_cluster_contributions",
    "bootstrap_confidence_intervals",
}
ATTRIBUTES = {
    "append",
    "ceil",
    "choice",
    "exp",
    "extend",
    "findall",
    "finditer",
    "floor",
    "get",
    "group",
    "items",
    "replace",
    "setdefault",
    "sort",
    "strip",
    "sub",
    "values",
    "Random",
}
BUILTINS = {
    "dict": dict,
    "enumerate": enumerate,
    "float": float,
    "int": int,
    "len": len,
    "list": list,
    "max": max,
    "range": range,
    "set": set,
    "sorted": sorted,
    "str": str,
    "sum": sum,
    "tuple": tuple,
    "zip": zip,
    "ValueError": ValueError,
}
MANIFEST = Path(__file__).resolve().parents[1] / "research/corpus/cngeo-metric125.json"


def load_metrics(path):
    manifest = json.loads(MANIFEST.read_text(encoding="utf8"))
    code = path.read_bytes()
    if sha256(code).hexdigest() != manifest["source_sha256"]:
        raise ValueError("reviewed metric source fingerprint changed")
    nodes = [
        node
        for node in ast.parse(code).body
        if isinstance(node, ast.FunctionDef) and node.name in FUNCTIONS
    ]
    if {node.name for node in nodes} != FUNCTIONS:
        raise ValueError("required metric functions are unavailable")
    for node in ast.walk(ast.Module(body=nodes, type_ignores=[])):
        if (
            isinstance(node, ast.Import | ast.ImportFrom)
            or (isinstance(node, ast.Attribute) and node.attr not in ATTRIBUTES)
            or (isinstance(node, ast.Name) and node.id.startswith("__"))
            or (isinstance(node, ast.FunctionDef) and node.decorator_list)
        ):
            raise ValueError("reviewed fragments must not access external services")
    scope = {
        "__builtins__": BUILTINS,
        "Any": Any,
        "math": math,
        "random": random,
        "re": re,
        **{key: re.compile(expr) for key, expr in manifest["patterns"].items()},
        "SOURCE_RANKS": [1, 2, 3, 4, 5],
        "BOOTSTRAP_METRICS": manifest["bootstrap_metrics"],
    }
    # Only the content-addressed, inspected function declarations reach this point.
    exec(compile(ast.Module(body=nodes, type_ignores=[]), str(path), "exec"), scope)  # noqa: S102
    return scope


def reproduce(metrics):
    scores = metrics["parse_answer_metrics"](
        "甲【来源1】。乙【来源1】【来源2】。", "clean"
    )
    assert scores[1]["citation_count"] == 2
    assert math.isclose(scores[1]["citation_share"], 2 / 3)
    assert math.isclose(scores[1]["word_share"], 0.75)
    assert math.isclose(scores[2]["word_share"], 0.25)
    assert scores[1]["position_word_share"] > scores[1]["word_share"]
    row = {"query_id": "q1", "domain": "d1", "platform": "local-control"}
    for base, gain in metrics["BOOTSTRAP_METRICS"].values():
        row[base] = 2.0
        row[gain] = 0.5
    rows = [row, row | {"platform": "second-local-control"}]
    boot = metrics["bootstrap_confidence_intervals"](rows, [["platform"]], 100, 125, 0)
    assert len(boot[("platform",)]) == 2
    for intervals in boot[("platform",)].values():
        assert intervals["visibility_relative_ci_low"] == 0.25
        assert intervals["visibility_relative_ci_high"] == 0.25
    zero_base = row | {"baseline_visibility": 0}
    missing = metrics["bootstrap_confidence_intervals"](
        [zero_base], [["domain"]], 20, 125, 0
    )
    assert missing[("domain",)][("d1",)]["visibility_relative_ci_low"] is None
    return {
        "work_package": "BUILD-125",
        "python": sys.version.split()[0],
        "execution": "ISOLATED_REVIEWED_FUNCTIONS_ONLY",
        "upstream_functions": sorted(FUNCTIONS),
        "local_synthetic_checks": 3,
        "citation_target1_share": round(scores[1]["citation_share"], 6),
        "content_target1_share": scores[1]["word_share"],
        "paired_cluster_fixture_ci": [0.25, 0.25],
        "zero_baseline_interval": None,
        "network_model_calls": 0,
        "paper_results_reproduced": False,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("audited_python_file", type=Path)
    parser.add_argument("receipt", type=Path)
    args = parser.parse_args()
    args.receipt.write_text(
        json.dumps(reproduce(load_metrics(args.audited_python_file)), indent=2) + "\n",
        encoding="utf8",
    )


if __name__ == "__main__":
    main()
