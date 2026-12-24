import argparse
import json
from pathlib import Path

from .runner import run_experiment


def main():
    cli = argparse.ArgumentParser()
    cli.add_argument("config", type=Path)
    cli.add_argument("output", type=Path)
    cli.add_argument("--max-tasks", type=int)
    opts = cli.parse_args()
    result = run_experiment(
        json.loads(opts.config.read_bytes()), opts.output, max_tasks=opts.max_tasks
    )
    print(result["status"], result["done"], result["total"], result["summary"])


if __name__ == "__main__":
    main()
