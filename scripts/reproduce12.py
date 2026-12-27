"""Freeze a complete local synthetic rerun plus a standalone, stdlib-only cross-check."""

import argparse
import json
import platform
import subprocess
import sys
from importlib.metadata import version
from pathlib import Path

from geo.studio import paper12
from geo.studio.lab2_design import Study, execute_study, prepare
from geo.studio.paper12 import VERSION, artifacts, check, encode, sha, verify
from geo.studio.qc5 import audit_export

PROJECT = Path(__file__).resolve().parents[1]


def git(*args):
    return subprocess.check_output(
        ["git", "-C", str(PROJECT), *args], text=True, encoding="utf8"
    ).strip()


def source_lock():
    files = [Path(__file__).resolve(), Path(paper12.__file__).resolve()]
    for name, module in sorted(sys.modules.copy().items()):
        if name.startswith("geo.") and getattr(module, "__file__", None):
            path = Path(module.__file__).resolve()
            check(
                path.is_relative_to(PROJECT),
                "project package must come from this checkout",
            )
            files.append(path)
    versions = {
        p.relative_to(PROJECT).as_posix(): sha(p.read_bytes())
        for p in sorted(set(files))
    }
    # A source ZIP has no revision database. Never borrow an enclosing repository.
    if not (PROJECT / ".git").exists():
        return {
            "base_commit": None,
            "executor_commit": None,
            "qc_commit": None,
            "source_sha256": versions,
            "source_tree": sha(encode(versions)),
            "note": "Extracted sources. Runtime file digests only, Git provenance unavailable.",
        }
    return {
        "base_commit": git("rev-parse", "HEAD"),
        "executor_commit": git(
            "log", "-1", "--format=%H", "--", "src/geo/studio/lab2_design.py"
        ),
        "qc_commit": git("log", "-1", "--format=%H", "--", "src/geo/studio/qc5.py"),
        "source_sha256": versions,
        "source_tree": sha(encode(versions)),
        "note": "Base commit plus exact runtime source digests. The exported independent checker is also pinned as verify.py.",
    }


def rerun(bundle, space):
    registration = bundle["registration"]
    study = Study.model_validate(registration["config"])
    check(
        study.dataset == "demo"
        and study.design == "单因素"
        and study.model == "bm25"
        and study.primary == "evidence_coverage"
        and study.split == "sentence"
        and study.alternate_split == "fixed"
        and study.preregister
        and not study.strategies
        and not registration["links"]
        and not registration["protocol"]["real_model"],
        "only the local, synthetic two-arm BM25 design is supported",
    )
    exp, _ = prepare(None, space, study)
    check(
        not exp.dense and [a.id for a in exp.arms] == ["A", "B"],
        "unsupported arm or index",
    )
    audit = audit_export(bundle, space=space)
    check(
        audit["status"] == "MATCH"
        and audit["traces"]["status"] == "MATCH"
        and audit["quality"]["status"] != "BLOCKED",
        "manifest, observations, QC or trace check failed",
    )
    actual = execute_study(
        None, {"space": space, "payload": registration}, lambda _: None
    )
    check(
        json.loads(encode(actual)) == bundle["result"],
        "full local experiment rerun differs",
    )
    return exp.model_dump(mode="json"), audit


def export(source, space, output):
    source = Path(source)
    output = Path(output)
    check(
        not output.exists() or output.is_dir() and not any(output.iterdir()),
        "select a new or empty output directory",
    )
    data = source.read_bytes()
    bundle = json.loads(data)
    exp, audit = rerun(bundle, space)
    code = source_lock()
    config = {
        "space": space,
        "registration": bundle["registration"],
        "experiment": exp,
        "code": code,
        "method": "Equal family weights, paired B minus A. Two-sided exact sign flips, 999 family bootstraps.",
        "standard_library_command": "python verify.py",
        "project_command": 'python scripts/reproduce12.py --source "<reproduction>/input/paired.json" '
        + '--space "'
        + space
        + '" --output "<new-directory>"',
    }
    environment = {
        "system": platform.system(),
        "architecture": platform.machine(),
        "os_release": platform.release(),
        "python": platform.python_version(),
        "implementation": platform.python_implementation(),
        "packages": {
            key: version(key)
            for key in (
                "numpy",
                "pydantic",
                "sqlalchemy",
                "ortools",
                "fastapi",
                "jsonschema",
            )
        },
        "solver": "uv.lock",
        "platform_calls": 0,
        "production": False,
    }
    inputs = {
        "input/paired.json": data,
        "config.json": encode(config),
        "audit.json": encode(audit),
        "environment.json": encode(environment),
        "verify.py": Path(paper12.__file__).read_bytes(),
        "uv.lock": (PROJECT / "uv.lock").read_bytes(),
        "pyproject.toml": (PROJECT / "pyproject.toml").read_bytes(),
    }
    outputs = artifacts(bundle, config, audit)
    lock = {
        "version": VERSION,
        "code": code,
        "experiment": bundle["registration"]["id"],
        "seed": exp["seed"],
        "source": "SYNTHETIC_LOCAL",
        "dataset": audit["quality"]["dataset_hash"],
        "registration_stamp": bundle["registration"]["stamp"],
        "full_rerun": "MATCH",
        "inputs": {k: sha(v) for k, v in inputs.items()},
        "outputs": {k: sha(v) for k, v in outputs.items()},
    }
    for name, content in {**inputs, **outputs, "lock.json": encode(lock)}.items():
        path = output / name
        path.parent.mkdir(parents=True, exist_ok=True)
        with path.open("xb") as stream:
            stream.write(content)
    return verify(output)


def main():
    p = argparse.ArgumentParser(description=__doc__)
    p.add_argument("--source", type=Path, required=True)
    p.add_argument("--space", required=True)
    p.add_argument("--output", type=Path, required=True)
    args = p.parse_args()
    stats = export(args.source, args.space, args.output)
    print("FULL_RERUN_AND_INDEPENDENT_CHECK_MATCH", json.dumps(stats, sort_keys=True))


if __name__ == "__main__":
    main()
