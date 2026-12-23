"""Replay Phase13 Python assets from a temporary copy using a portable package root."""

import argparse
import json
import os
import shutil
import subprocess
import sys
from pathlib import Path
from tempfile import TemporaryDirectory

SANDBOX = "/working_dir/c_65cc417c3a9f9458/phase13"
PROGRAMS = (
    "experiment_cost_model.py",
    "power_simulation.py",
    "causal_estimators.py",
    "drift_detection.py",
    "offline_policy_evaluation.py",
    "citation_parser.py",
    "experiment_runner.py",
    "validate_all_assets.py",
)


def run(root: Path, output: Path) -> dict:
    output.mkdir(parents=True, exist_ok=True)
    results = {}
    env = os.environ | {"PYTHONUTF8": "1", "PYTHONDONTWRITEBYTECODE": "1"}
    with TemporaryDirectory(prefix="geo-phase13-") as staging:
        copy = Path(staging) / "Phase 13"
        shutil.copytree(root, copy, ignore=shutil.ignore_patterns("__pycache__"))
        for script in sorted((copy / "assets").glob("*.py")):
            content = script.read_text(encoding="utf-8")
            if SANDBOX in content:
                content = "from pathlib import Path\n" + content.replace(
                    f'"{SANDBOX}"', "str(Path(__file__).resolve().parents[1])"
                )
                for name in ("runner", "power", "drift", "ope"):
                    filename = f"{name}_{'replay' if name == 'runner' else 'simulation'}_results.json"
                    content = content.replace(
                        f'"{SANDBOX}/simulation_outputs/{filename}"',
                        f'Path(__file__).resolve().parents[1] / "simulation_outputs" / "{filename}"',
                    )
                script.write_text(content, encoding="utf-8")
        for name in PROGRAMS:
            command = subprocess.run(
                [sys.executable, str(copy / "assets" / name)],
                capture_output=True,
                encoding="utf-8",
                timeout=120,
                env=env,
                cwd=staging,
                check=False,
            )
            results[name] = {"exit_code": command.returncode}
            (output / f"{name}.log").write_text(
                command.stdout + command.stderr, encoding="utf-8"
            )
        for name in ("simulation_outputs", "ACCEPTANCE_REPORT.json"):
            source = copy / name
            if source.is_dir():
                shutil.copytree(source, output / name, dirs_exist_ok=True)
            elif source.exists():
                shutil.copy2(source, output / name)
    return results


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("research_root", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    output = args.output.resolve()
    results = run(args.research_root.resolve(), output)
    (output / "portable_replay.json").write_text(
        json.dumps(results, indent=2) + "\n", encoding="utf-8"
    )
    if any(result["exit_code"] for result in results.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    main()
