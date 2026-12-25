"""Rerun the locked synthetic experiment from the extracted local source tree."""

import hashlib
import json
import platform
import sys
from importlib.metadata import version
from pathlib import Path

ROOT = Path(__file__).resolve().parent


def check(ok, message):
    if not ok:
        raise ValueError(message)


def validate(root):
    files = json.loads((root / "files.json").read_bytes())
    actual = {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}
    check(
        actual == set(files) | {"files.json"},
        "incomplete or unexpected package contents",
    )
    for name, fingerprint in files.items():
        path = root / name
        check(
            path.resolve().is_relative_to(root) and not path.is_symlink(),
            "file outside package",
        )
        check(
            hashlib.sha256(path.read_bytes()).hexdigest() == fingerprint,
            "file differs: " + name,
        )
    repro = root / "reproduction"
    lock = json.loads((repro / "lock.json").read_bytes())
    for name, digest in lock["code"]["source_sha256"].items():
        check(
            files["runtime/" + name] == digest, "runtime differs from frozen experiment"
        )
    return repro


def main():
    check(sys.flags.isolated and sys.dont_write_bytecode, "run python -I -B rerun.py")
    repro = validate(ROOT)
    env = json.loads((repro / "environment.json").read_bytes())
    check(platform.python_version() == env["python"], "different Python version")
    for name, want in env["packages"].items():
        check(version(name) == want, "different dependency: " + name)
    code = ROOT / "runtime"
    sys.path[:0] = [str(code / "src"), str(code / "scripts")]
    from reproduce12 import rerun, verify

    verify(repro)
    config = json.loads((repro / "config.json").read_bytes())
    data = json.loads((repro / "input/paired.json").read_bytes())
    experiment, audit = rerun(data, config["space"])
    check(
        experiment == config["experiment"]
        and audit == json.loads((repro / "audit.json").read_bytes()),
        "configuration or audit differs",
    )
    for name, module in sys.modules.copy().items():
        if name == "geo" or name.startswith("geo.") or name == "reproduce12":
            path = getattr(module, "__file__", None)
            if path:
                check(
                    Path(path).resolve().is_relative_to(code),
                    "unexpected module: " + name,
                )
    print("FULL_RERUN_MATCH", config["registration"]["id"], "SYNTHETIC_LOCAL")


if __name__ == "__main__":
    main()
