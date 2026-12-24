"""Offline evaluation of a Studio export or a build_lab manifest and result."""

import argparse
import json
from hashlib import sha256
from pathlib import Path

from geo.build_lab.contracts import Experiment
from geo.studio.qc5 import audit_export, audit_result, audit_traces, quality


def read(path):
    data = path.read_bytes()
    return json.loads(data), sha256(data).hexdigest()


def main():
    p = argparse.ArgumentParser(description=__doc__)
    choice = p.add_mutually_exclusive_group(required=True)
    choice.add_argument(
        "--export", type=Path, help="Studio registration/result JSON bundle (demo only)"
    )
    choice.add_argument("--config", type=Path, help="Frozen build_lab experiment JSON")
    p.add_argument(
        "--space", help="Original demo space, required to verify the full manifest"
    )
    p.add_argument("--result", type=Path, help="build_lab results.json")
    p.add_argument("--metric", help="Preregistered primary metric for --result")
    p.add_argument(
        "--policy", type=Path, help="Prespecified quality thresholds as JSON"
    )
    p.add_argument("--output", required=True, type=Path, help="New report file")
    args = p.parse_args()
    if args.export and (args.result or args.metric) or args.config and args.space:
        p.error("Choose a Studio export or a standalone build_lab run.")
    if bool(args.result) != bool(args.metric):
        p.error("--result requires --metric and vice versa.")
    policy = read(args.policy)[0] if args.policy else None
    config, source = read(args.export or args.config)
    if args.export:
        report = audit_export(config, space=args.space, policy=policy)
    else:
        exp = Experiment.model_validate(config)
        report = {"status": "NOT_RUN", "external_calls": 0, "production": False}
        rows = None
        if args.result:
            result, report["result_sha256"] = read(args.result)
            report["audit"] = audit_result(exp, result, args.metric)
            report["status"] = report["audit"]["status"]
            rows = result.get("rows") if isinstance(result.get("rows"), list) else []
            report["traces"] = audit_traces(exp, rows)
            if report["status"] == "MATCH":
                report["status"] = report["traces"]["status"]
        report["quality"] = quality(exp, rows=rows, policy=policy)
    report["source_sha256"] = source
    serialized = json.dumps(report, ensure_ascii=False, indent=2, allow_nan=False)
    args.output.parent.mkdir(parents=True, exist_ok=True)
    with args.output.open("x", encoding="utf-8") as f:
        f.write(serialized + "\n")
    print("statistics", report["status"], "quality", report["quality"]["status"])
    return (
        1
        if report["status"] == "MISMATCH" or report["quality"]["status"] == "BLOCKED"
        else 0
    )


if __name__ == "__main__":
    raise SystemExit(main())
